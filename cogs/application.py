import discord
from discord.ext import commands
from discord import app_commands
import json
from typing import Optional
from views.application_views import ApplicationView, ApplicationModal, ReviewView
from utils.arabic_text import ArabicText

class Application(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
    
    @app_commands.command(name="setup_apply", description="إعداد نظام التقديم")
    @app_commands.describe(
        application_channel="قناة التقديم",
        evaluation_channel="قناة التقييم", 
        staff_role="رتبة الطاقم العادي",
        admin_role="رتبة الطاقم العليا"
    )
    async def setup_apply(
        self,
        interaction: discord.Interaction,
        application_channel: discord.TextChannel,
        evaluation_channel: discord.TextChannel,
        staff_role: discord.Role,
        admin_role: discord.Role
    ):
        """Setup application system"""
        # Check permissions
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message(
                ArabicText.NO_PERMISSION,
                ephemeral=True
            )
            return
        
        # Save settings to database
        await self.bot.db.set_guild_settings(
            interaction.guild.id,
            application_channel=application_channel.id,
            evaluation_channel=evaluation_channel.id,
            staff_role=staff_role.id,
            admin_role=admin_role.id
        )
        
        # Create application embed and view
        embed = discord.Embed(
            title="📋 تقديم طلب إدارة",
            description="اضغط على الزر أدناه لتقديم طلب انضمام للطاقم الإداري",
            color=0x0099ff
        )
        embed.add_field(
            name="📋 المتطلبات",
            value="• العمر: 16 سنة أو أكثر\n• الخبرة في الإدارة\n• التفرغ والنشاط\n• احترام القوانين",
            inline=False
        )
        embed.add_field(
            name="⚠️ تنبيه",
            value="التقديم مرة واحدة فقط، تأكد من إجاباتك قبل الإرسال",
            inline=False
        )
        embed.set_footer(text="نظام إدارة الطاقم")
        
        view = ApplicationView(self.bot)
        
        await application_channel.send(embed=embed, view=view)
        
        embed_success = discord.Embed(
            title="✅ تم إعداد النظام بنجاح",
            description=f"**قناة التقديم:** {application_channel.mention}\n**قناة التقييم:** {evaluation_channel.mention}\n**رتبة الطاقم:** {staff_role.mention}\n**رتبة الإدارة:** {admin_role.mention}",
            color=0x00ff00
        )
        
        await interaction.response.send_message(embed=embed_success, ephemeral=True)
    
    @app_commands.command(name="set_questions", description="تحديد أسئلة التقديم")
    async def set_questions(self, interaction: discord.Interaction):
        """Set application questions"""
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message(
                ArabicText.NO_PERMISSION,
                ephemeral=True
            )
            return
        
        modal = QuestionModal(self.bot)
        await interaction.response.send_modal(modal)
    
    @app_commands.command(name="blacklist", description="إضافة أو إزالة من القائمة السوداء")
    @app_commands.describe(
        user="العضو",
        action="الإجراء",
        reason="السبب"
    )
    @app_commands.choices(action=[
        app_commands.Choice(name="إضافة", value="add"),
        app_commands.Choice(name="إزالة", value="remove")
    ])
    async def blacklist(
        self,
        interaction: discord.Interaction,
        user: discord.Member,
        action: str,
        reason: str = None
    ):
        """Manage blacklist"""
        settings = await self.bot.db.get_guild_settings(interaction.guild.id)
        if not settings:
            await interaction.response.send_message(
                ArabicText.SYSTEM_NOT_SETUP,
                ephemeral=True
            )
            return
        
        # Check if user has admin role
        admin_role = interaction.guild.get_role(settings['admin_role'])
        if not admin_role or admin_role not in interaction.user.roles:
            await interaction.response.send_message(
                ArabicText.NO_PERMISSION,
                ephemeral=True
            )
            return
        
        if action == "add":
            await self.bot.db.add_to_blacklist(
                user.id,
                interaction.guild.id,
                reason or "لا يوجد سبب محدد",
                interaction.user.id
            )
            
            embed = discord.Embed(
                title="⚫ تم إضافة العضو للقائمة السوداء",
                description=f"**العضو:** {user.mention}\n**السبب:** {reason or 'لا يوجد سبب محدد'}",
                color=0xff0000
            )
            
            # Send DM to user
            try:
                dm_embed = discord.Embed(
                    title="⚫ تم إضافتك للقائمة السوداء",
                    description=f"**السيرفر:** {interaction.guild.name}\n**السبب:** {reason or 'لا يوجد سبب محدد'}",
                    color=0xff0000
                )
                await user.send(embed=dm_embed)
            except:
                pass
        
        else:  # remove
            await self.bot.db.remove_from_blacklist(user.id, interaction.guild.id)
            
            embed = discord.Embed(
                title="✅ تم إزالة العضو من القائمة السوداء",
                description=f"**العضو:** {user.mention}",
                color=0x00ff00
            )
            
            # Send DM to user
            try:
                dm_embed = discord.Embed(
                    title="✅ تم إزالتك من القائمة السوداء",
                    description=f"**السيرفر:** {interaction.guild.name}\nيمكنك الآن التقديم مرة أخرى",
                    color=0x00ff00
                )
                await user.send(embed=dm_embed)
            except:
                pass
        
        await interaction.response.send_message(embed=embed, ephemeral=True)

class QuestionModal(discord.ui.Modal):
    def __init__(self, bot):
        super().__init__(title="إعداد أسئلة التقديم")
        self.bot = bot
        
        self.questions = discord.ui.TextInput(
            label="الأسئلة (سؤال واحد في كل سطر)",
            style=discord.TextStyle.paragraph,
            placeholder="ما هو عمرك؟\nما هي خبرتك في الإدارة؟\nلماذا تريد الانضمام للطاقم؟",
            max_length=2000,
            required=True
        )
        self.add_item(self.questions)
    
    async def on_submit(self, interaction: discord.Interaction):
        questions_list = [q.strip() for q in self.questions.value.split('\n') if q.strip()]
        
        if len(questions_list) == 0:
            await interaction.response.send_message(
                "❌ يجب إدخال سؤال واحد على الأقل!",
                ephemeral=True
            )
            return
        
        if len(questions_list) > 10:
            await interaction.response.send_message(
                "❌ الحد الأقصى 10 أسئلة!",
                ephemeral=True
            )
            return
        
        await self.bot.db.set_guild_settings(
            interaction.guild.id,
            questions=json.dumps(questions_list)
        )
        
        embed = discord.Embed(
            title="✅ تم تحديث الأسئلة بنجاح",
            description=f"تم إضافة {len(questions_list)} سؤال",
            color=0x00ff00
        )
        
        questions_text = "\n".join([f"{i+1}. {q}" for i, q in enumerate(questions_list)])
        embed.add_field(name="الأسئلة", value=questions_text, inline=False)
        
        await interaction.response.send_message(embed=embed, ephemeral=True)
    
    @app_commands.command(name="delete_application", description="حذف تقديم بناءً على رقم الطلب")
    async def delete_application(self, interaction: discord.Interaction, app_id: int):
        """Delete an application by ID"""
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
        
        # Get application details
        app_data = await self.bot.db.get_application(app_id)
        if not app_data:
            await interaction.response.send_message(
                "❌ لم يتم العثور على الطلب",
                ephemeral=True
            )
            return
        
        if app_data['status'] == 'deleted':
            await interaction.response.send_message(
                "❌ هذا الطلب محذوف بالفعل",
                ephemeral=True
            )
            return
        
        # Delete the application
        await self.bot.db.delete_application(app_id, interaction.user.id)
        
        # Get user info
        try:
            user = await self.bot.fetch_user(app_data['user_id'])
            user_mention = user.mention
            user_name = user.display_name
        except:
            user_mention = f"<@{app_data['user_id']}>"
            user_name = "مستخدم غير معروف"
        
        # Send confirmation
        embed = discord.Embed(
            title="🗑️ تم حذف التقديم",
            description=f"تم حذف طلب {user_mention} بنجاح.\n\n"
                       f"**رقم الطلب:** {app_id}\n"
                       f"**حُذف بواسطة:** {interaction.user.mention}\n"
                       f"**ملاحظة:** يمكن للمستخدم التقديم مرة أخرى فوراً.",
            color=0xff6b6b
        )
        embed.set_footer(text="نظام إدارة التقديمات")
        
        await interaction.response.send_message(embed=embed, ephemeral=True)
        
        # Send DM to user
        try:
            dm_embed = discord.Embed(
                title="🗑️ تم حذف تقديمك",
                description=f"تم حذف تقديمك في سيرفر **{interaction.guild.name}**",
                color=0xff6b6b
            )
            dm_embed.add_field(
                name="📋 معلومات",
                value=f"• رقم الطلب: {app_id}\n"
                      f"• حُذف بواسطة: {interaction.user.display_name}\n"
                      f"• يمكنك التقديم مرة أخرى الآن فوراً",
                inline=False
            )
            await user.send(embed=dm_embed)
        except:
            pass

    @app_commands.command(name="apply", description="التقديم للطاقم بشكل مباشر")
    async def apply_command(self, interaction: discord.Interaction):
        """Apply for staff directly through command"""
        # Check if system is set up
        settings = await self.bot.db.get_guild_settings(interaction.guild.id)
        if not settings:
            await interaction.response.send_message(
                ArabicText.SYSTEM_NOT_SETUP,
                ephemeral=True
            )
            return
        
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
        
        # Check if user already has staff role
        staff_roles = await self.bot.db.get_staff_roles(interaction.guild.id)
        user_role_ids = {role.id for role in interaction.user.roles}
        
        if any(role_id in staff_roles for role_id in user_role_ids):
            embed = discord.Embed(
                title="⚠️ أنت في الطاقم بالفعل",
                description="أنت عضو في الطاقم بالفعل.",
                color=0xffa500
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return
        
        # Check administrator status to bypass cooldown and pending checks
        user_has_admin = interaction.user.guild_permissions.administrator
        
        # Check if user has pending application - Skip for administrators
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
                time_left = f"{hours} ساعات و {minutes} دقيقة" if hours > 0 else f"{minutes} دقيقة"
                
                embed = discord.Embed(
                    title="⏰ فترة انتظار",
                    description=f"يجب انتظار {time_left} قبل التقديم مرة أخرى.",
                    color=0xffa500
                )
                await interaction.response.send_message(embed=embed, ephemeral=True)
                return
        
        # Check if questions are set
        if not settings.get('questions'):
            await interaction.response.send_message(
                "❌ لم يتم إعداد أسئلة التقديم بعد!",
                ephemeral=True
            )
            return
        
        # Start interactive interview
        from views.application_views import InteractiveApplicationView
        view = InteractiveApplicationView(self.bot, interaction.user, interaction.guild.id)
        
        embed = discord.Embed(
            title="📝 مقابلة التقديم للطاقم",
            description="سيتم بدء مقابلة تفاعلية في الرسائل الخاصة.\n\n"
                       "**تعليمات:**\n"
                       "• أجب على الأسئلة واحداً تلو الآخر\n" 
                       "• يجب الإجابة على جميع الأسئلة\n"
                       "• يمكنك كتابة 'إلغاء' لإلغاء المقابلة\n"
                       "• يمكنك كتابة 'انهاء' لإنهاء المقابلة مبكراً",
            color=0x0099ff
        )
        
        await interaction.response.send_message(embed=embed, ephemeral=True)
        await view.start_interview()

    @app_commands.command(name="setup", description="إعداد البوت - الأمر الأساسي")
    async def setup_command(self, interaction: discord.Interaction):
        """Basic setup command for bot configuration"""
        # Check permissions
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message(
                ArabicText.NO_PERMISSION,
                ephemeral=True
            )
            return
        
        embed = discord.Embed(
            title="⚙️ إعداد نظام إدارة الطاقم",
            description="مرحباً بك في نظام إدارة الطاقم!\n\n"
                       "**الأوامر المتاحة:**\n"
                       "• `/setup_apply` - إعداد نظام التقديم\n"
                       "• `/set_questions` - تحديد أسئلة التقديم\n"
                       "• `/blacklist` - إدارة القائمة السوداء\n"
                       "• `/apply` - التقديم للطاقم مباشرة\n"
                       "• `/delete_application` - حذف تقديم معين\n\n"
                       "**ابدأ بـ `/setup_apply` لإعداد النظام**",
            color=0x0099ff
        )
        embed.add_field(
            name="📋 المتطلبات الأساسية",
            value="• قناة للتقديمات\n• قناة لتقييم المتقدمين\n• رتبة للطاقم العادي\n• رتبة للإدارة العليا",
            inline=False
        )
        embed.set_footer(text="استخدم الأوامر أعلاه لبدء الإعداد")
        
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="promote_admin", description="ترقية شخص لإداري مباشرة (لأصحاب صلاحية Administrator)")
    @app_commands.describe(member="العضو المراد ترقيته", role="رتبة الطاقم المراد إعطاؤها")
    async def promote_admin(self, interaction: discord.Interaction, member: discord.Member, role: discord.Role):
        """Promote someone to admin directly (for Administrator permission holders)"""
        # Check if user has administrator permissions
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message(
                "❌ هذا الأمر متاح فقط لأصحاب صلاحية Administrator",
                ephemeral=True
            )
            return
        
        # Check if system is set up
        settings = await self.bot.db.get_guild_settings(interaction.guild.id)
        if not settings:
            await interaction.response.send_message(
                ArabicText.SYSTEM_NOT_SETUP,
                ephemeral=True
            )
            return
        
        # Check if the role is a staff role
        staff_roles = await self.bot.db.get_staff_roles(interaction.guild.id)
        if role.id not in staff_roles:
            await interaction.response.send_message(
                f"❌ الرتبة {role.mention} ليست من رتب الطاقم المسجلة في النظام",
                ephemeral=True  
            )
            return
        
        # Check if member already has the role
        if role in member.roles:
            await interaction.response.send_message(
                f"⚠️ {member.mention} لديه رتبة {role.mention} بالفعل",
                ephemeral=True
            )
            return
        
        try:
            # Add the role
            await member.add_roles(role, reason=f"تم ترقيته بواسطة {interaction.user.display_name} (Administrator)")
            
            # Create success embed
            embed = discord.Embed(
                title="✅ تم الترقية بنجاح",
                description=f"تم ترقية {member.mention} إلى رتبة {role.mention}",
                color=0x00ff00
            )
            embed.add_field(
                name="📋 تفاصيل الترقية",
                value=f"• **المرقى:** {member.mention}\n"
                      f"• **الرتبة الجديدة:** {role.mention}\n"
                      f"• **تم بواسطة:** {interaction.user.mention}\n"  
                      f"• **الحالة:** تم قبوله تلقائياً (صلاحية Administrator)",
                inline=False
            )
            embed.set_footer(text="سيتم إرسال رسالة ترحيب للعضو تلقائياً")
            
            await interaction.response.send_message(embed=embed, ephemeral=True)
            
            # The on_member_update event will handle the rest (welcome message and admin notification)
            
        except discord.Forbidden:
            await interaction.response.send_message(
                "❌ البوت لا يملك صلاحية لإعطاء هذه الرتبة",
                ephemeral=True
            )
        except Exception as e:
            await interaction.response.send_message(
                f"❌ حدث خطأ أثناء الترقية: {str(e)}",
                ephemeral=True
            )

async def setup(bot):
    await bot.add_cog(Application(bot))
