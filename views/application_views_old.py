import discord
import json
from typing import Dict, List
from utils.arabic_text import ArabicText
from config import Config

class ApplicationView(discord.ui.View):
    def __init__(self, bot):
        super().__init__(timeout=None)
        self.bot = bot
    
    @discord.ui.button(label="📋 تقديم طلب إدارة", style=discord.ButtonStyle.primary, emoji="📋")
    async def apply_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        # Check if system is set up
        settings = await self.bot.db.get_guild_settings(interaction.guild.id)
        if not settings:
            await interaction.response.send_message(
                ArabicText.SYSTEM_NOT_SETUP,
                ephemeral=True
            )
            return
        
        # Check if user is blacklisted
        if await self.bot.db.is_blacklisted(interaction.user.id, interaction.guild.id):
            await interaction.response.send_message(
                ArabicText.BLACKLISTED,
                ephemeral=True
            )
            return
        
        # Check if user has pending application
        if await self.bot.db.has_pending_application(interaction.user.id, interaction.guild.id):
            await interaction.response.send_message(
                ArabicText.PENDING_APPLICATION,
                ephemeral=True
            )
            return
        
        # Check if user already has staff role
        staff_roles = await self.bot.db.get_staff_roles(interaction.guild.id)
        user_role_ids = {role.id for role in interaction.user.roles}
        
        if any(role_id in staff_roles for role_id in user_role_ids):
            await interaction.response.send_message(
                "❌ أنت عضو في الطاقم بالفعل!",
                ephemeral=True
            )
            return
        
        # Send private confirmation message first
        try:
            confirm_view = ApplicationPrivateConfirmView(self.bot)
            embed = discord.Embed(
                title="📋 تأكيد التقديم",
                description="هل أنت متأكد من رغبتك في التقديم لعضوية الطاقم الإداري؟\n\n⚠️ **تنبيه:** يمكنك التقديم مرة واحدة فقط، تأكد من جاهزيتك قبل المتابعة.",
                color=0xffaa00
            )
            
            await interaction.user.send(embed=embed, view=confirm_view)
            
            # Respond to the button click
            await interaction.response.send_message(
                "✅ تم إرسال رسالة تأكيد في الرسائل الخاصة!",
                ephemeral=True
            )
        except discord.Forbidden:
            # Fallback to ephemeral message if DMs are closed
            confirm_view = ApplicationConfirmView(self.bot)
            embed = discord.Embed(
                title="📋 تأكيد التقديم",
                description="⚠️ **تنبيه:** لا يمكن إرسال رسائل خاصة إليك!\n\nهل أنت متأكد من رغبتك في التقديم لعضوية الطاقم الإداري؟\n\nيمكنك التقديم مرة واحدة فقط، تأكد من جاهزيتك قبل المتابعة.",
                color=0xffaa00
            )
            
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
        
        # Send application modal with guild_id
        modal = ApplicationModal(self.bot, questions, self.guild_id)
        await interaction.response.send_modal(modal)
    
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
        
        # Send application modal
        modal = ApplicationModal(self.bot, questions)
        await interaction.response.send_modal(modal)
    
    @discord.ui.button(label="❌ إلغاء", style=discord.ButtonStyle.red)
    async def cancel_application(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = discord.Embed(
            title="❌ تم إلغاء التقديم",
            description="يمكنك المحاولة مرة أخرى في أي وقت.",
            color=0xff0000
        )
        
        await interaction.response.edit_message(embed=embed, view=None)

class ApplicationModal(discord.ui.Modal):
    def __init__(self, bot, questions: List[str], guild_id=None):
        super().__init__(title="استمارة التقديم", timeout=Config.APPLICATION_TIMEOUT)
        self.bot = bot
        self.questions = questions
        self.guild_id = guild_id
        self.answers = {}
        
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
            # Create application in database
            app_id = await self.bot.db.create_application(
                interaction.user.id,
                interaction.guild.id,
                self.answers
            )
            
            # Get settings for review channel
            settings = await self.bot.db.get_guild_settings(interaction.guild.id)
            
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
            eval_channel = interaction.guild.get_channel(settings['evaluation_channel'])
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
        
        # Add remaining questions (up to 5)
        for i, question in enumerate(remaining_questions[:5]):
            text_input = discord.ui.TextInput(
                label=f"س{len(previous_answers)+i+1}: {question[:45]}...",
                placeholder=question,
                style=discord.TextStyle.paragraph,
                max_length=1000,
                required=True
            )
            self.add_item(text_input)
    
    async def on_submit(self, interaction: discord.Interaction):
        # Collect answers
        for i, item in enumerate(self.children):
            self.answers[self.remaining_questions[i]] = item.value
        
        # If still more questions, continue
        if len(self.remaining_questions) > 5:
            remaining = self.remaining_questions[5:]
            next_modal = ApplicationModalContinued(self.bot, remaining, self.answers)
            await interaction.response.send_modal(next_modal)
        else:
            # Submit application
            await self._submit_application(interaction)
    
    async def _submit_application(self, interaction: discord.Interaction):
        try:
            # Create application in database
            app_id = await self.bot.db.create_application(
                interaction.user.id,
                interaction.guild.id,
                self.answers
            )
            
            # Get settings for review channel
            settings = await self.bot.db.get_guild_settings(interaction.guild.id)
            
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
            
            # Add answers (split if too many)
            for i, (question, answer) in enumerate(self.answers.items(), 1):
                if len(embed.fields) >= 25:  # Discord limit
                    break
                embed.add_field(
                    name=f"س{i}: {question}",
                    value=answer[:1024],
                    inline=False
                )
            
            embed.set_thumbnail(url=interaction.user.display_avatar.url)
            embed.set_footer(text=f"رقم الطلب: {app_id}")
            
            # Create review view
            review_view = ReviewView(self.bot, app_id)
            
            # Send to evaluation channel
            eval_channel = interaction.guild.get_channel(settings['evaluation_channel'])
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

class ReviewView(discord.ui.View):
    def __init__(self, bot, app_id: int):
        super().__init__(timeout=None)
        self.bot = bot
        self.app_id = app_id
    
    @discord.ui.button(label="✅ قبول", style=discord.ButtonStyle.green)
    async def accept_application(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._process_application(interaction, "accepted", "تم قبول طلبك!")
    
    @discord.ui.button(label="❌ رفض", style=discord.ButtonStyle.red)
    async def reject_application(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = ReasonModal(self.bot, self.app_id, "rejected")
        await interaction.response.send_modal(modal)
    
    @discord.ui.button(label="⚫ قائمة سوداء", style=discord.ButtonStyle.grey)
    async def blacklist_application(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = ReasonModal(self.bot, self.app_id, "blacklisted")
        await interaction.response.send_modal(modal)
    
    async def _process_application(self, interaction: discord.Interaction, status: str, dm_message: str, reason: str = None):
        # Check permissions
        settings = await self.bot.db.get_guild_settings(interaction.guild.id)
        if not settings:
            await interaction.response.send_message(
                ArabicText.SYSTEM_NOT_SETUP,
                ephemeral=True
            )
            return
        
        admin_role = interaction.guild.get_role(settings['admin_role'])
        if not admin_role or admin_role not in interaction.user.roles:
            await interaction.response.send_message(
                ArabicText.NO_PERMISSION,
                ephemeral=True
            )
            return
        
        # Get application
        application = await self.bot.db.get_application(self.app_id)
        if not application:
            await interaction.response.send_message(
                "❌ لم يتم العثور على الطلب!",
                ephemeral=True
            )
            return
        
        # Update application status
        await self.bot.db.update_application_status(
            self.app_id,
            status,
            interaction.user.id,
            reason
        )
        
        # Get applicant
        applicant = interaction.guild.get_member(application['user_id'])
        
        if status == "accepted" and applicant:
            # Give staff role
            staff_role = interaction.guild.get_role(settings['staff_role'])
            if staff_role:
                try:
                    await applicant.add_roles(staff_role, reason="تم قبوله في الطاقم")
                except discord.Forbidden:
                    pass
        
        elif status == "blacklisted":
            # Add to blacklist
            await self.bot.db.add_to_blacklist(
                application['user_id'],
                interaction.guild.id,
                reason or "تم رفض الطلب وإضافة للقائمة السوداء",
                interaction.user.id
            )
        
        # Send detailed DM to applicant
        if applicant:
            try:
                if status == "accepted":
                    embed = discord.Embed(
                        title="🎉 تم قبول طلبك!",
                        description=f"**مبروك!** تم قبولك في طاقم **{interaction.guild.name}**",
                        color=0x00ff00
                    )
                    embed.add_field(
                        name="🎖️ مرحباً بك في الفريق",
                        value="تم إضافة رتبة الطاقم إليك تلقائياً\nسيتم إنشاء تقييم لك من قبل الأعضاء الآخرين",
                        inline=False
                    )
                    embed.add_field(
                        name="📋 خطوات مهمة",
                        value="• اقرأ القوانين والتعليمات\n• تعرف على باقي أعضاء الطاقم\n• ابدأ في مساعدة الأعضاء",
                        inline=False
                    )
                elif status == "rejected":
                    embed = discord.Embed(
                        title="❌ تم رفض طلبك",
                        description=f"نأسف لإعلامك أنه تم رفض طلبك للانضمام لطاقم **{interaction.guild.name}**",
                        color=0xff0000
                    )
                    embed.add_field(
                        name="💡 يمكنك المحاولة مرة أخرى",
                        value="لا تيأس! يمكنك تحسين مهاراتك والتقديم مرة أخرى لاحقاً",
                        inline=False
                    )
                    if reason:
                        embed.add_field(name="سبب الرفض", value=reason, inline=False)
                else:  # blacklisted
                    embed = discord.Embed(
                        title="⚫ تم إضافتك للقائمة السوداء",
                        description=f"تم رفض طلبك وإضافتك للقائمة السوداء في **{interaction.guild.name}**",
                        color=0x2f3136
                    )
                    embed.add_field(
                        name="⚠️ تنبيه مهم",
                        value="لن تتمكن من التقديم مرة أخرى إلا إذا تم رفع القائمة السوداء عنك",
                        inline=False
                    )
                    if reason:
                        embed.add_field(name="السبب", value=reason, inline=False)
                
                embed.set_footer(text=f"رقم الطلب: {self.app_id}")
                await applicant.send(embed=embed)
            except discord.Forbidden:
                # User has DMs closed, try to notify in guild if possible
                pass
        
        # Update message
        status_text = "✅ تم القبول" if status == "accepted" else "❌ تم الرفض" if status == "rejected" else "⚫ تم إضافة للقائمة السوداء"
        color = 0x00ff00 if status == "accepted" else 0xff0000
        
        embed = discord.Embed(
            title=f"📋 {status_text}",
            description=f"**تم المراجعة بواسطة:** {interaction.user.mention}\n**رقم الطلب:** {self.app_id}",
            color=color
        )
        
        if reason:
            embed.add_field(name="السبب", value=reason, inline=False)
        
        # Disable all buttons
        for item in self.children:
            item.disabled = True
        
        await interaction.response.edit_message(embed=embed, view=self)

class ReasonModal(discord.ui.Modal):
    def __init__(self, bot, app_id: int, status: str):
        title = "سبب الرفض" if status == "rejected" else "سبب القائمة السوداء"
        super().__init__(title=title)
        self.bot = bot
        self.app_id = app_id
        self.status = status
        
        self.reason = discord.ui.TextInput(
            label="السبب",
            style=discord.TextStyle.paragraph,
            placeholder="اكتب سبب الرفض أو إضافة للقائمة السوداء...",
            max_length=1000,
            required=True
        )
        self.add_item(self.reason)
    
    async def on_submit(self, interaction: discord.Interaction):
        dm_message = "تم رفض طلبك" if self.status == "rejected" else "تم رفض طلبك وإضافتك للقائمة السوداء"
        
        # Get the review view to process
        view = ReviewView(self.bot, self.app_id)
        await view._process_application(interaction, self.status, dm_message, self.reason.value)
