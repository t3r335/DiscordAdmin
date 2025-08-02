import discord
from discord import app_commands
from discord.ext import commands
import json
import asyncio
from typing import List, Dict
from config import Config
from utils.arabic_text import ArabicText


def get_guild_id_safely(interaction: discord.Interaction, stored_guild_id=None):
    """Get guild_id safely for both DM and server interactions"""
    return stored_guild_id or (interaction.guild.id if interaction.guild else None)


class ApplicationView(discord.ui.View):
    def __init__(self, bot):
        super().__init__(timeout=None)
        self.bot = bot

    @discord.ui.button(label="📝 التقديم للطاقم", style=discord.ButtonStyle.primary, custom_id="apply_button")
    async def apply_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        # Check if user is blacklisted
        blacklisted = await self.bot.db.is_blacklisted(interaction.user.id, interaction.guild.id)
        if blacklisted:
            embed = discord.Embed(
                title="⚫ لا يمكنك التقديم",
                description="أنت في القائمة السوداء ولا يمكنك التقديم.",
                color=0xff0000
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        # Check admin permissions once (multiple methods for better detection)
        user_has_admin = False
        if interaction.guild:
            # Get member object for more accurate permission checking
            member = interaction.guild.get_member(interaction.user.id)
            if not member:
                try:
                    member = await interaction.guild.fetch_member(interaction.user.id)
                except:
                    member = None
            
            if member:
                # Method 1: Check guild permissions from member object
                user_has_admin = member.guild_permissions.administrator
                
                # Method 2: Check if user has admin role or high management permissions
                if not user_has_admin:
                    user_has_admin = (
                        member.guild_permissions.manage_guild or
                        member.guild_permissions.manage_roles or
                        member.guild_permissions.ban_members
                    )
                
                # Method 3: Check if user is guild owner
                if not user_has_admin:
                    user_has_admin = member.id == interaction.guild.owner_id
                
                # Method 4: Check specific role names (fallback)
                if not user_has_admin:
                    admin_role_names = ['admin', 'administrator', 'مدير', 'إدارة', 'owner', 'مالك']
                    user_roles = [role.name.lower() for role in member.roles]
                    user_has_admin = any(admin_name in role_name for admin_name in admin_role_names for role_name in user_roles)
                
                # Method 5: Temporary override for testing (you can add your user ID here)
                # Replace 'YOUR_USER_ID' with your actual Discord user ID
                test_admin_ids = []  # Add your user ID here for testing
                if not user_has_admin and member.id in test_admin_ids:
                    user_has_admin = True
        
        # Check if user already has pending application - Skip for administrators
        if not user_has_admin:
            has_pending = await self.bot.db.has_pending_application(interaction.user.id, interaction.guild.id)
            if has_pending:
                embed = discord.Embed(
                    title="⏳ لديك طلب معلق",
                    description="لديك طلب معلق بالفعل. يرجى انتظار الرد على طلبك الحالي.",
                    color=0xffa500
                )
                await interaction.response.send_message(embed=embed, ephemeral=True)
                return
        
        # Check cooldown (12 hours) - Skip for administrators
        if not user_has_admin:
            can_apply, remaining_seconds = await self.bot.db.can_apply_again(interaction.user.id, interaction.guild.id)
            if not can_apply:
                hours = remaining_seconds // 3600
                minutes = (remaining_seconds % 3600) // 60
                
                embed = discord.Embed(
                    title="⏰ يجب الانتظار",
                    description=f"يمكنك التقديم مرة أخرى بعد **{hours} ساعة و {minutes} دقيقة**.\n\nنظام التقديم يسمح بتقديم واحد كل 12 ساعة.",
                    color=0xffa500
                )
                embed.add_field(
                    name="💡 نصيحة",
                    value="استغل هذا الوقت لتحسين مهاراتك والمشاركة أكثر في السيرفر!",
                    inline=False
                )
                await interaction.response.send_message(embed=embed, ephemeral=True)
                return

        # Try to send private confirmation first
        try:
            title = "📝 تأكيد التقديم للطاقم"
            description = f"مرحباً {interaction.user.mention}!\n\n"
            
            if user_has_admin:
                title = "🔧 تقديم المدير (وضع الاختبار)"
                description += "كمدير، يمكنك التقديم متعدد المرات لأغراض الاختبار.\n\n"
            
            description += "للبدء في عملية التقديم للطاقم، يرجى الضغط على زر التأكيد أدناه.\n\n" \
                          "**ملاحظة:** سيتم إرسال استمارة التقديم هنا في الرسائل الخاصة."
            
            embed = discord.Embed(
                title=title,
                description=description,
                color=0x0099ff if not user_has_admin else 0xff6600
            )
            
            info_value = "• تأكد من أن الرسائل الخاصة مفتوحة\n" \
                        "• استمارة التقديم ستظهر بعد الضغط على التأكيد\n" \
                        "• يمكنك إلغاء التقديم في أي وقت"
            
            if user_has_admin:
                info_value += "\n• المديرون لا يخضعون لقيود الانتظار أو الطلبات المعلقة"
            
            embed.add_field(
                name="📋 معلومات مهمة",
                value=info_value,
                inline=False
            )
            
            confirm_view = ApplicationPrivateConfirmView(self.bot, interaction.guild.id)
            await interaction.user.send(embed=embed, view=confirm_view)
            
            # Send confirmation to user in server
            status_msg = "✅ تم إرسال رسالة تأكيد إلى الرسائل الخاصة."
            if user_has_admin:
                status_msg += f"\n🔧 تم التعرف عليك كمدير - يمكنك التقديم بدون قيود!"
            else:
                # Debug info for troubleshooting
                if interaction.guild:
                    member = interaction.guild.get_member(interaction.user.id)
                    if member:
                        role_names = [role.name for role in member.roles]
                        status_msg += f"\n🔍 للمطور: أدوارك الحالية: {', '.join(role_names[:3])}..."
                        status_msg += f"\nUser ID: {member.id}"
            await interaction.response.send_message(
                status_msg,
                ephemeral=True
            )
            
        except discord.Forbidden:
            # Fallback to server if DM fails
            embed = discord.Embed(
                title="📝 تأكيد التقديم للطاقم", 
                description=f"مرحباً {interaction.user.mention}!\n\n"
                           "للبدء في عملية التقديم للطاقم، يرجى الضغط على زر التأكيد أدناه.\n\n"
                           "**تنبيه:** لا يمكن إرسال رسائل خاصة إليك. الاستمارة ستظهر هنا.",
                color=0xffa500
            )
            
            confirm_view = ApplicationConfirmView(self.bot)
            await interaction.response.send_message(embed=embed, view=confirm_view, ephemeral=True)


class ApplicationPrivateConfirmView(discord.ui.View):
    def __init__(self, bot, guild_id):
        super().__init__(timeout=300)  # 5 minutes timeout
        self.bot = bot
        self.guild_id = guild_id
    
    @discord.ui.button(label="✅ تأكيد التقديم", style=discord.ButtonStyle.green)
    async def confirm_application(self, interaction: discord.Interaction, button: discord.ui.Button):
        # Get questions using stored guild_id
        settings = await self.bot.db.get_guild_settings(self.guild_id)
        if not settings or not settings.get('questions'):
            await interaction.response.send_message(
                "❌ لم يتم إعداد أسئلة التقديم بعد!",
                ephemeral=True
            )
            return
        
        questions = json.loads(settings['questions'])
        
        # Start interactive interview instead of modal
        await interaction.response.edit_message(
            embed=discord.Embed(
                title="🤖 مقابلة التقديم التفاعلية",
                description="سأطرح عليك الأسئلة واحد تلو الآخر. اكتب إجابتك في الدردشة وسأنتقل للسؤال التالي.",
                color=0x0099ff
            ),
            view=None
        )
        
        # Start the interactive interview
        interview = InteractiveInterview(self.bot, interaction.user, self.guild_id, questions)
        await interview.start_interview(interaction.followup)
    
    @discord.ui.button(label="❌ إلغاء", style=discord.ButtonStyle.red)
    async def cancel_application(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = discord.Embed(
            title="❌ تم إلغاء التقديم",
            description="يمكنك المحاولة مرة أخرى في أي وقت.",
            color=0xff0000
        )
        
        await interaction.response.edit_message(embed=embed, view=None)


class ApplicationConfirmView(discord.ui.View):
    def __init__(self, bot):
        super().__init__(timeout=300)  # 5 minutes timeout
        self.bot = bot
    
    @discord.ui.button(label="✅ تأكيد التقديم", style=discord.ButtonStyle.green)
    async def confirm_application(self, interaction: discord.Interaction, button: discord.ui.Button):
        # Get questions
        settings = await self.bot.db.get_guild_settings(interaction.guild.id)
        if not settings or not settings.get('questions'):
            await interaction.response.send_message(
                "❌ لم يتم إعداد أسئلة التقديم بعد!",
                ephemeral=True
            )
            return
        
        questions = json.loads(settings['questions'])
        
        # Start interactive interview instead of modal
        await interaction.response.edit_message(
            embed=discord.Embed(
                title="🤖 مقابلة التقديم التفاعلية",
                description="سأطرح عليك الأسئلة واحد تلو الآخر. اكتب إجابتك في الدردشة وسأنتقل للسؤال التالي.",
                color=0x0099ff
            ),
            view=None
        )
        
        # Start the interactive interview
        interview = InteractiveInterview(self.bot, interaction.user, interaction.guild.id, questions)
        await interview.start_interview(interaction.followup)
    
    @discord.ui.button(label="❌ إلغاء", style=discord.ButtonStyle.red)
    async def cancel_application(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = discord.Embed(
            title="❌ تم إلغاء التقديم",
            description="يمكنك المحاولة مرة أخرى في أي وقت.",
            color=0xff0000
        )
        
        await interaction.response.edit_message(embed=embed, view=None)


class ApplicationModal(discord.ui.Modal):
    def __init__(self, bot, questions: List[str], guild_id=None, original_message=None):
        super().__init__(title="استمارة التقديم", timeout=Config.APPLICATION_TIMEOUT)
        self.bot = bot
        self.questions = questions
        self.guild_id = guild_id
        self.answers = {}
        self.original_message = original_message
        
        # Add up to 5 questions (Discord limit)
        for i, question in enumerate(questions[:5]):
            text_input = discord.ui.TextInput(
                label=f"س{i+1}: {question[:45]}...", # Truncate for label
                placeholder=question,
                style=discord.TextStyle.paragraph,
                max_length=1000,
                required=True
            )
            self.add_item(text_input)
    
    async def on_submit(self, interaction: discord.Interaction):
        # Collect answers
        for i, item in enumerate(self.children):
            if hasattr(item, 'value'):
                self.answers[self.questions[i]] = item.value
        
        # If more than 5 questions, continue with next modal
        if len(self.questions) > 5:
            remaining_questions = self.questions[5:]
            next_modal = ApplicationModalContinued(self.bot, remaining_questions, self.answers, self.guild_id)
            await interaction.response.send_modal(next_modal)
        else:
            # Submit application
            await self._submit_application(interaction)
    
    async def _submit_application(self, interaction: discord.Interaction):
        try:
            # Get guild_id safely for both DM and server interactions
            guild_id = get_guild_id_safely(interaction, self.guild_id)
            if not guild_id:
                await interaction.response.send_message(
                    "❌ خطأ: لا يمكن تحديد السيرفر",
                    ephemeral=True
                )
                return
            
            # Create application in database
            app_id = await self.bot.db.create_application(
                interaction.user.id,
                guild_id,
                self.answers
            )
            
            # Get settings for review channel
            settings = await self.bot.db.get_guild_settings(guild_id)
            
            # Get the guild object
            guild = self.bot.get_guild(guild_id)
            if not guild:
                await interaction.response.send_message(
                    "❌ خطأ: لا يمكن الوصول للسيرفر",
                    ephemeral=True
                )
                return
            
            # Create review embed
            embed = discord.Embed(
                title="📋 طلب إدارة جديد",
                description=f"**المتقدم:** {interaction.user.mention}\n**تاريخ التقديم:** <t:{int(interaction.created_at.timestamp())}:F>",
                color=0x0099ff
            )
            
            # Add user info
            embed.add_field(
                name="📊 معلومات المتقدم",
                value=f"**الاسم:** {interaction.user.display_name}\n**تاريخ إنشاء الحساب:** <t:{int(interaction.user.created_at.timestamp())}:D>\n**الرقم التعريفي:** {interaction.user.id}",
                inline=False
            )
            
            # Add answers
            for i, (question, answer) in enumerate(self.answers.items(), 1):
                embed.add_field(
                    name=f"س{i}: {question}",
                    value=answer[:1024],  # Limit to Discord's field value limit
                    inline=False
                )
            
            embed.set_thumbnail(url=interaction.user.display_avatar.url)
            embed.set_footer(text=f"رقم الطلب: {app_id}")
            
            # Create review view
            review_view = ReviewView(self.bot, app_id)
            
            # Send to evaluation channel (assuming it's the review channel)
            eval_channel = guild.get_channel(settings['evaluation_channel'])
            if eval_channel:
                await eval_channel.send(embed=embed, view=review_view)
            
            # Confirm to user
            success_embed = discord.Embed(
                title="✅ تم إرسال طلبك بنجاح",
                description="تم إرسال طلب الإدارة الخاص بك للمراجعة. ستتلقى رد في الرسائل الخاصة عند اتخاذ قرار بشأن طلبك.",
                color=0x00ff00
            )
            success_embed.add_field(
                name="رقم الطلب",
                value=str(app_id),
                inline=True
            )
            
            await interaction.response.send_message(embed=success_embed, ephemeral=True)
            
        except Exception as e:
            await interaction.response.send_message(
                f"❌ حدث خطأ في إرسال الطلب: {str(e)}",
                ephemeral=True
            )


class ApplicationModalContinued(discord.ui.Modal):
    def __init__(self, bot, remaining_questions: List[str], previous_answers: Dict, guild_id=None):
        super().__init__(title="استمارة التقديم - تكملة", timeout=Config.APPLICATION_TIMEOUT)
        self.bot = bot
        self.remaining_questions = remaining_questions
        self.guild_id = guild_id
        self.answers = previous_answers.copy()
        
        # Add up to 5 more questions
        for i, question in enumerate(remaining_questions[:5]):
            text_input = discord.ui.TextInput(
                label=f"س{len(previous_answers)+i+1}: {question[:35]}...",
                placeholder=question,
                style=discord.TextStyle.paragraph,
                max_length=1000,
                required=True
            )
            self.add_item(text_input)
    
    async def on_submit(self, interaction: discord.Interaction):
        # Collect answers from current modal
        for i, item in enumerate(self.children):
            if hasattr(item, 'value'):
                self.answers[self.remaining_questions[i]] = item.value
        
        # If still more questions, continue
        if len(self.remaining_questions) > 5:
            remaining = self.remaining_questions[5:]
            next_modal = ApplicationModalContinued(self.bot, remaining, self.answers, self.guild_id)
            await interaction.response.send_modal(next_modal)
        else:
            # Submit final application
            await self._submit_application(interaction)
    
    async def _submit_application(self, interaction: discord.Interaction):
        try:
            # Get guild_id safely for both DM and server interactions
            guild_id = get_guild_id_safely(interaction, self.guild_id)
            if not guild_id:
                await interaction.response.send_message(
                    "❌ خطأ: لا يمكن تحديد السيرفر",
                    ephemeral=True
                )
                return
            
            # Create application in database
            app_id = await self.bot.db.create_application(
                interaction.user.id,
                guild_id,
                self.answers
            )
            
            # Get settings for review channel
            settings = await self.bot.db.get_guild_settings(guild_id)
            
            # Get the guild object
            guild = self.bot.get_guild(guild_id)
            if not guild:
                await interaction.response.send_message(
                    "❌ خطأ: لا يمكن الوصول للسيرفر",
                    ephemeral=True
                )
                return
            
            # Create review embed
            embed = discord.Embed(
                title="📋 طلب إدارة جديد",
                description=f"**المتقدم:** {interaction.user.mention}\n**تاريخ التقديم:** <t:{int(interaction.created_at.timestamp())}:F>",
                color=0x0099ff
            )
            
            # Add user info
            embed.add_field(
                name="📊 معلومات المتقدم",
                value=f"**الاسم:** {interaction.user.display_name}\n**تاريخ إنشاء الحساب:** <t:{int(interaction.user.created_at.timestamp())}:D>\n**الرقم التعريفي:** {interaction.user.id}",
                inline=False
            )
            
            # Add answers
            for i, (question, answer) in enumerate(self.answers.items(), 1):
                embed.add_field(
                    name=f"س{i}: {question}",
                    value=answer[:1024],  # Limit to Discord's field value limit
                    inline=False
                )
            
            embed.set_thumbnail(url=interaction.user.display_avatar.url)
            embed.set_footer(text=f"رقم الطلب: {app_id}")
            
            # Create review view
            review_view = ReviewView(self.bot, app_id)
            
            # Send to evaluation channel
            eval_channel = guild.get_channel(settings['evaluation_channel'])
            if eval_channel:
                await eval_channel.send(embed=embed, view=review_view)
            
            # Try to delete the original application message in the application channel
            try:
                app_channel = guild.get_channel(settings.get('application_channel'))
                if app_channel:
                    # Find the application message and delete it
                    async for message in app_channel.history(limit=100):
                        if (message.embeds and 
                            any("تقديم طلب انضمام للطاقم الإداري" in embed.title for embed in message.embeds)):
                            await message.delete()
                            break
            except:
                pass  # Ignore if we can't delete the message
            
            # Confirm to user
            success_embed = discord.Embed(
                title="✅ تم إرسال طلبك بنجاح",
                description="تم إرسال طلب الإدارة الخاص بك للمراجعة. ستتلقى رد في الرسائل الخاصة عند اتخاذ قرار بشأن طلبك.",
                color=0x00ff00
            )
            success_embed.add_field(
                name="رقم الطلب",
                value=str(app_id),
                inline=True
            )
            
            await interaction.response.send_message(embed=success_embed, ephemeral=True)
            
        except Exception as e:
            await interaction.response.send_message(
                f"❌ حدث خطأ في إرسال الطلب: {str(e)}",
                ephemeral=True
            )


class ReviewView(discord.ui.View):
    def __init__(self, bot, app_id):
        super().__init__(timeout=None)
        self.bot = bot
        self.app_id = app_id

    @discord.ui.button(label="✅ قبول", style=discord.ButtonStyle.green, custom_id="accept_app")
    async def accept_application(self, interaction: discord.Interaction, button: discord.ui.Button):
        settings = await self.bot.db.get_guild_settings(interaction.guild.id)
        if not settings:
            await interaction.response.send_message(
                ArabicText.SYSTEM_NOT_SETUP,
                ephemeral=True
            )
            return

        # Check permissions
        admin_role = interaction.guild.get_role(settings['admin_role'])
        if not admin_role or admin_role not in interaction.user.roles:
            await interaction.response.send_message(
                ArabicText.NO_PERMISSION,
                ephemeral=True
            )
            return

        # Get application details
        app_data = await self.bot.db.get_application(self.app_id)
        if not app_data:
            await interaction.response.send_message(
                "❌ لم يتم العثور على الطلب",
                ephemeral=True
            )
            return

        # Get user
        user = interaction.guild.get_member(app_data['user_id'])
        if not user:
            try:
                user = await interaction.guild.fetch_member(app_data['user_id'])
            except:
                await interaction.response.send_message(
                    "❌ لا يمكن العثور على المتقدم",
                    ephemeral=True
                )
                return

        # Add staff role
        staff_role = interaction.guild.get_role(settings['staff_role'])
        if staff_role:
            try:
                await user.add_roles(staff_role)
            except Exception as e:
                await interaction.response.send_message(
                    f"❌ فشل في إضافة رتبة الطاقم: {str(e)}",
                    ephemeral=True
                )
                return

        # Update application status
        await self.bot.db.update_application_status(self.app_id, 'accepted', interaction.user.id)

        # Note: DM notification will be sent after automatic evaluation approval
        # No DM sent here to avoid duplicate messages

        # Mark this as a bot-approved role addition to trigger evaluation
        self.bot._pending_bot_role_additions = getattr(self.bot, '_pending_bot_role_additions', set())
        self.bot._pending_bot_role_additions.add(user.id)

        # Update the original message
        embed = discord.Embed(
            title="✅ تم قبول الطلب",
            description=f"تم قبول طلب {user.mention} بواسطة {interaction.user.mention}",
            color=0x00ff00
        )
        embed.set_footer(text=f"رقم الطلب: {self.app_id}")

        await interaction.response.edit_message(embed=embed, view=None)

    @discord.ui.button(label="❌ رفض", style=discord.ButtonStyle.red, custom_id="reject_app")
    async def reject_application(self, interaction: discord.Interaction, button: discord.ui.Button):
        settings = await self.bot.db.get_guild_settings(interaction.guild.id)
        if not settings:
            await interaction.response.send_message(
                ArabicText.SYSTEM_NOT_SETUP,
                ephemeral=True
            )
            return

        # Check permissions
        admin_role = interaction.guild.get_role(settings['admin_role'])
        if not admin_role or admin_role not in interaction.user.roles:
            await interaction.response.send_message(
                ArabicText.NO_PERMISSION,
                ephemeral=True
            )
            return

        # Get application details
        app_data = await self.bot.db.get_application(self.app_id)
        if not app_data:
            await interaction.response.send_message(
                "❌ لم يتم العثور على الطلب",
                ephemeral=True
            )
            return

        # Get user
        try:
            user = await self.bot.fetch_user(app_data['user_id'])
        except:
            await interaction.response.send_message(
                "❌ لا يمكن العثور على المتقدم",
                ephemeral=True
            )
            return

        # Update application status and add to blacklist
        await self.bot.db.update_application_status(self.app_id, 'rejected', interaction.user.id)
        await self.bot.db.add_to_blacklist(
            app_data['user_id'],
            interaction.guild.id,
            "تم رفض الطلب",
            interaction.user.id
        )

        # Note: No DM sent for manual rejection to keep notifications consistent
        # Only automatic evaluation rejection sends DMs

        # Update the original message
        embed = discord.Embed(
            title="❌ تم رفض الطلب",
            description=f"تم رفض طلب {user.mention} بواسطة {interaction.user.mention}",
            color=0xff0000
        )
        embed.set_footer(text=f"رقم الطلب: {self.app_id}")

        await interaction.response.edit_message(embed=embed, view=None)

    @discord.ui.button(label="🗑️ حذف", style=discord.ButtonStyle.gray, custom_id="delete_app")
    async def delete_application(self, interaction: discord.Interaction, button: discord.ui.Button):
        settings = await self.bot.db.get_guild_settings(interaction.guild.id)
        if not settings:
            await interaction.response.send_message(
                ArabicText.SYSTEM_NOT_SETUP,
                ephemeral=True
            )
            return

        # Check permissions
        admin_role = interaction.guild.get_role(settings['admin_role'])
        if not admin_role or admin_role not in interaction.user.roles:
            await interaction.response.send_message(
                ArabicText.NO_PERMISSION,
                ephemeral=True
            )
            return

        # Get application details
        app_data = await self.bot.db.get_application(self.app_id)
        if not app_data:
            await interaction.response.send_message(
                "❌ لم يتم العثور على الطلب",
                ephemeral=True
            )
            return

        # Delete the application
        await self.bot.db.delete_application(self.app_id, interaction.user.id)

        # Get user
        try:
            user = await self.bot.fetch_user(app_data['user_id'])
        except:
            user = None

        # Send DM to user if possible
        if user:
            try:
                dm_embed = discord.Embed(
                    title="🗑️ تم حذف تقديمك",
                    description=f"تم حذف تقديمك في سيرفر **{interaction.guild.name}**",
                    color=0xff6b6b
                )
                dm_embed.add_field(
                    name="📋 معلومات",
                    value=f"• رقم الطلب: {self.app_id}\n"
                          f"• حُذف بواسطة: {interaction.user.display_name}\n"
                          f"• يمكنك التقديم مرة أخرى الآن فوراً",
                    inline=False
                )
                await user.send(embed=dm_embed)
            except:
                pass

        # Update the original message
        embed = discord.Embed(
            title="🗑️ تم حذف الطلب",
            description=f"تم حذف الطلب بواسطة {interaction.user.mention}\n\n**ملاحظة:** يمكن للمستخدم التقديم مرة أخرى فوراً.",
            color=0xff6b6b
        )
        embed.set_footer(text=f"رقم الطلب: {self.app_id}")

        await interaction.response.edit_message(embed=embed, view=None)


class InteractiveInterview:
    def __init__(self, bot, user, guild_id, questions):
        self.bot = bot
        self.user = user
        self.guild_id = guild_id
        self.questions = questions
        self.answers = {}
        self.current_question = 0
        self.interview_active = False
        
    async def start_interview(self, followup):
        """Start the interactive interview process"""
        self.interview_active = True
        
        # Send welcome message
        embed = discord.Embed(
            title="🎤 بدء المقابلة التفاعلية",
            description=f"مرحباً {self.user.mention}! سأطرح عليك {len(self.questions)} سؤال.\n\n"
                       "**تعليمات:**\n"
                       "• اكتب إجابتك في الدردشة\n"
                       "• يجب الإجابة على جميع الأسئلة\n"
                       "• اكتب `إلغاء` لإلغاء المقابلة\n"
                       "• اكتب `انهاء` عند الانتهاء من جميع الأسئلة",
            color=0x0099ff
        )
        embed.set_footer(text="مهلة زمنية: 10 دقائق للمقابلة كاملة")
        
        await followup.send(embed=embed)
        
        # Start listening for responses
        self.bot.add_listener(self.on_message, "on_message")
        
        # Ask first question
        await self.ask_next_question(followup)
        
        # Set timeout
        asyncio.create_task(self.interview_timeout())
    
    async def ask_next_question(self, channel):
        """Ask the next question in the interview"""
        if self.current_question >= len(self.questions):
            await self.finish_interview(channel)
            return
        
        question = self.questions[self.current_question]
        
        embed = discord.Embed(
            title=f"📝 السؤال {self.current_question + 1}/{len(self.questions)}",
            description=question,
            color=0x0099ff
        )
        embed.add_field(
            name="💬 كيفية الإجابة",
            value="اكتب إجابتك في الدردشة أدناه. يجب الإجابة على جميع الأسئلة.",
            inline=False
        )
        
        await channel.send(embed=embed)
    
    async def on_message(self, message):
        """Handle user responses during interview"""
        # Ignore if not from the interview user or if interview not active
        if (message.author.id != self.user.id or 
            not self.interview_active or 
            not isinstance(message.channel, discord.DMChannel)):
            return
        
        content = message.content.strip()
        
        # Handle special commands
        if content.lower() in ["إلغاء", "cancel"]:
            await self.cancel_interview(message.channel)
            return
        elif content.lower() in ["انهاء", "finish"]:
            await self.finish_interview(message.channel)
            return
        
        # Record answer
        question = self.questions[self.current_question]
        self.answers[question] = content
        
        # Confirm answer received
        embed = discord.Embed(
            title="✅ تم تسجيل إجابتك",
            description=f"**السؤال:** {question}\n**إجابتك:** {content[:200]}{'...' if len(content) > 200 else ''}",
            color=0x00ff00
        )
        await message.channel.send(embed=embed)
        
        # Move to next question
        self.current_question += 1
        await asyncio.sleep(1)  # Small delay before next question
        await self.ask_next_question(message.channel)
    
    async def finish_interview(self, channel):
        """Finish the interview and submit application"""
        self.interview_active = False
        self.bot.remove_listener(self.on_message, "on_message")
        
        if not self.answers:
            embed = discord.Embed(
                title="❌ لا توجد إجابات",
                description="لم تقم بالإجابة على أي سؤال. تم إلغاء التقديم.",
                color=0xff0000
            )
            await channel.send(embed=embed)
            return
        
        try:
            # Create application in database
            app_id = await self.bot.db.create_application(
                self.user.id,
                self.guild_id,
                self.answers
            )
            
            # Get settings for review channel
            settings = await self.bot.db.get_guild_settings(self.guild_id)
            
            # Get the guild object
            guild = self.bot.get_guild(self.guild_id)
            if not guild:
                await channel.send("❌ خطأ في الوصول للسيرفر")
                return
            
            # Send to review channel
            if settings and settings.get("evaluation_channel"):
                review_channel = guild.get_channel(settings["evaluation_channel"])
                if review_channel:
                    # Create review embed
                    embed = discord.Embed(
                        title="📋 طلب انضمام جديد للطاقم",
                        description=f"**المتقدم:** {self.user.mention}\n**رقم الطلب:** {app_id}",
                        color=0x0099ff
                    )
                    
                    # Add answers
                    for i, (question, answer) in enumerate(self.answers.items(), 1):
                        embed.add_field(
                            name=f"س{i}: {question[:100]}{'...' if len(question) > 100 else ''}",
                            value=answer[:1000] if answer else "لم يتم الإجابة",
                            inline=False
                        )
                    
                    embed.set_footer(text=f"تقديم تفاعلي • {len(self.answers)} إجابة")
                    
                    # Add review buttons
                    view = ReviewView(self.bot, app_id)
                    await review_channel.send(embed=embed, view=view)
            
            # Confirm to user
            embed = discord.Embed(
                title="✅ تم إرسال تقديمك بنجاح!",
                description=f"تم إرسال تقديمك للطاقم الإداري بنجاح!\n\n"
                           f"**رقم الطلب:** {app_id}\n"
                           f"**عدد الإجابات:** {len(self.answers)}\n\n"
                           "سيتم مراجعة طلبك قريباً وسنرسل لك النتيجة.",
                color=0x00ff00
            )
            await channel.send(embed=embed)
            
        except Exception as e:
            await channel.send(f"❌ حدث خطأ في إرسال الطلب: {str(e)}")
    
    async def cancel_interview(self, channel):
        """Cancel the interview"""
        self.interview_active = False
        self.bot.remove_listener(self.on_message, "on_message")
        
        embed = discord.Embed(
            title="❌ تم إلغاء المقابلة",
            description="تم إلغاء مقابلة التقديم. يمكنك المحاولة مرة أخرى في أي وقت.",
            color=0xff0000
        )
        await channel.send(embed=embed)
    
    async def interview_timeout(self):
        """Handle interview timeout"""
        await asyncio.sleep(600)  # 10 minutes timeout
        
        if self.interview_active:
            self.interview_active = False
            self.bot.remove_listener(self.on_message, "on_message")
            
            try:
                embed = discord.Embed(
                    title="⏰ انتهت مهلة المقابلة",
                    description="انتهت المهلة الزمنية للمقابلة (10 دقائق). يمكنك المحاولة مرة أخرى.",
                    color=0xff6600
                )
                await self.user.send(embed=embed)
            except:
                pass

