import discord
from discord.ext import commands
import asyncio
import logging
import os
from dotenv import load_dotenv
from config import Config
from database import Database

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('bot.log'),
        logging.StreamHandler()
    ]
)

class StaffBot(commands.Bot):
    def __init__(self):
        # Configure intents
        intents = discord.Intents.default()
        intents.message_content = True
        intents.members = True
        intents.guilds = True
        
        super().__init__(
            command_prefix=Config.PREFIX,
            intents=intents,
            help_command=None
        )
        
        self.db = Database()
        
    async def setup_hook(self):
        """Called when the bot is starting up"""
        # Initialize database
        await self.db.setup()
        
        # Load cogs
        cogs = [
            'cogs.application',
            'cogs.evaluation', 
            'cogs.points',
            'cogs.tickets'
        ]
        
        for cog in cogs:
            try:
                await self.load_extension(cog)
                logging.info(f'تم تحميل {cog} بنجاح')
            except Exception as e:
                logging.error(f'فشل تحميل {cog}: {e}')
        
        # Sync slash commands
        try:
            synced = await self.tree.sync()
            logging.info(f'تم مزامنة {len(synced)} أمر')
        except Exception as e:
            logging.error(f'فشل في مزامنة الأوامر: {e}')
    
    async def on_ready(self):
        """Called when bot is fully ready"""
        logging.info(f'{self.user} متصل ومستعد!')
        
        # Set bot presence
        await self.change_presence(
            activity=discord.Activity(
                type=discord.ActivityType.watching,
                name="نظام إدارة الطاقم"
            )
        )
    
    async def on_command_error(self, ctx, error):
        """Handle command errors"""
        if isinstance(error, commands.CommandNotFound):
            return
        elif isinstance(error, commands.MissingRequiredArgument):
            await ctx.send('❌ معامل مطلوب مفقود!', ephemeral=True)
        elif isinstance(error, commands.MissingPermissions):
            await ctx.send('❌ لا تملك الصلاحية لاستخدام هذا الأمر!', ephemeral=True)
        elif isinstance(error, commands.BotMissingPermissions):
            await ctx.send('❌ البوت لا يملك الصلاحية المطلوبة!', ephemeral=True)
        else:
            logging.error(f'خطأ غير متوقع: {error}')
            await ctx.send('❌ حدث خطأ غير متوقع!', ephemeral=True)
    
    async def on_application_command_error(self, interaction: discord.Interaction, error):
        """Handle slash command errors"""
        if not interaction.response.is_done():
            await interaction.response.send_message('❌ حدث خطأ!', ephemeral=True)
        logging.error(f'خطأ في الأمر المائل: {error}')

    async def on_member_update(self, before, after):
        """Handle member role updates for evaluation system"""
        # Check if staff role was added
        staff_roles = await self.db.get_staff_roles(after.guild.id)
        
        before_roles = set(role.id for role in before.roles)
        after_roles = set(role.id for role in after.roles)
        
        # Check if any staff role was added
        new_roles = after_roles - before_roles
        if any(role_id in staff_roles for role_id in new_roles):
            # Check if the person who added the role has administrator permissions
            # If so, auto-approve without evaluation
            guild_settings = await self.db.get_guild_settings(after.guild.id)
            if guild_settings and guild_settings.get('admin_role'):
                admin_role = after.guild.get_role(guild_settings['admin_role'])
                
                # Check audit logs to see who gave the role
                added_by_admin = False
                try:
                    async for entry in after.guild.audit_logs(limit=10, action=discord.AuditLogAction.member_role_update):
                        if (entry.target.id == after.id and 
                            any(role_id in [role.id for role in entry.after.roles] and 
                                role_id not in [role.id for role in entry.before.roles] 
                                for role_id in new_roles)):
                            # Check if the person who added the role has administrator permissions
                            if (entry.user.guild_permissions.administrator or 
                                (admin_role and admin_role in entry.user.roles)):
                                added_by_admin = True
                                break
                except:
                    pass  # If we can't check audit logs, proceed with normal evaluation
                
                if added_by_admin:
                    # Auto-approve without evaluation for administrator-added roles
                    try:
                        welcome_embed = discord.Embed(
                            title="🎉 مرحباً بك في الطاقم!",
                            description=f"تم قبولك في طاقم **{after.guild.name}** بواسطة الإدارة!\n\n"
                                       f"✅ **تم قبولك تلقائياً** لأنك تم إضافتك بواسطة شخص لديه صلاحية إدارية.",
                            color=0x00ff00
                        )
                        welcome_embed.add_field(
                            name="📋 معلومات مهمة",
                            value="• تم قبولك تلقائياً بدون تقييم\n• اقرأ القوانين والتعليمات جيداً\n• مرحباً بك في الفريق!",
                            inline=False
                        )
                        await after.send(embed=welcome_embed)
                    except discord.Forbidden:
                        pass
                    
                    # Notify admin channel about auto-approval
                    if guild_settings.get('evaluation_channel'):
                        eval_channel = after.guild.get_channel(guild_settings['evaluation_channel'])
                        if eval_channel:
                            admin_msg = (
                                f"✅ **تم قبول عضو الطاقم تلقائياً**\n\n"
                                f"👤 **العضو:** {after.mention}\n"
                                f"🛡️ **تمت الإضافة بواسطة إداري**\n\n"
                                f"*لا يحتاج لتقييم - تم القبول تلقائياً*\n\n"
                                f"*— SYSTEM*"
                            )
                            await eval_channel.send(admin_msg)
                    return  # Exit without creating evaluation
            
            # Normal evaluation process for non-admin additions
            eval_cog = self.get_cog('Evaluation')
            if eval_cog and hasattr(eval_cog, 'create_evaluation'):
                await eval_cog.create_evaluation(after)
                
                # Send welcome DM to new staff member
                try:
                    welcome_embed = discord.Embed(
                        title="🎉 مرحباً بك في الطاقم!",
                        description=f"تم قبولك في طاقم **{after.guild.name}**!\n\nسيتم تقييمك من قبل الأعضاء الآخرين في الطاقم. نتمنى لك التوفيق!",
                        color=0x00ff00
                    )
                    welcome_embed.add_field(
                        name="📋 معلومات مهمة",
                        value="• سيتم إنشاء تقييم لك تلقائياً\n• يمكن للطاقم التصويت الإيجابي أو السلبي\n• اقرأ القوانين والتعليمات جيداً",
                        inline=False
                    )
                    await after.send(embed=welcome_embed)
                except discord.Forbidden:
                    pass

# Initialize and run bot
if __name__ == '__main__':
    bot = StaffBot()
    
    try:
        if Config.TOKEN:
            bot.run(Config.TOKEN)
        else:
            logging.error('DISCORD_TOKEN غير متوفر')
    except Exception as e:
        logging.error(f'فشل في تشغيل البوت: {e}')
