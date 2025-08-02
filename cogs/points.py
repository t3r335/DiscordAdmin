import discord
from discord.ext import commands
from discord import app_commands
from typing import Optional
from utils.arabic_text import ArabicText
from config import Config

class Points(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
    
    @app_commands.command(name="warning", description="إعطاء تحذير لعضو")
    @app_commands.describe(
        user="العضو المراد تحذيره",
        reason="سبب التحذير",
        evidence="رابط الدليل أو وصف"
    )
    async def warning(
        self,
        interaction: discord.Interaction,
        user: discord.Member,
        reason: str,
        evidence: str = None
    ):
        """Give warning to a user"""
        # Check if user has staff role
        if not await self._check_staff_permission(interaction):
            return
        
        if user == interaction.user:
            await interaction.response.send_message(
                "❌ لا يمكنك إعطاء تحذير لنفسك!",
                ephemeral=True
            )
            return
        
        points = Config.get_points('WARNING')
        
        # Add points to staff member
        await self.bot.db.add_points(
            interaction.user.id,
            interaction.guild.id,
            points,
            'WARNING',
            target_user=user.id,
            reason=reason,
            evidence=evidence
        )
        
        # Create warning embed
        embed = discord.Embed(
            title="⚠️ تحذير",
            description=f"**العضو:** {user.mention}\n**السبب:** {reason}\n**المسؤول:** {interaction.user.mention}",
            color=0xffaa00
        )
        
        if evidence:
            embed.add_field(name="الدليل", value=evidence, inline=False)
        
        embed.add_field(name="النقاط المكتسبة", value=f"+{points} نقطة", inline=True)
        embed.set_footer(text=f"ID: {user.id}")
        
        await interaction.response.send_message(embed=embed)
        
        # Send DM to warned user
        try:
            dm_embed = discord.Embed(
                title="⚠️ تم إعطاؤك تحذير",
                description=f"**السيرفر:** {interaction.guild.name}\n**السبب:** {reason}\n**المسؤول:** {interaction.user.display_name}",
                color=0xffaa00
            )
            if evidence:
                dm_embed.add_field(name="الدليل", value=evidence, inline=False)
            
            await user.send(embed=dm_embed)
        except:
            pass
    
    @app_commands.command(name="mute", description="كتم عضو")
    @app_commands.describe(
        user="العضو المراد كتمه",
        duration="مدة الكتم (بالدقائق)",
        reason="سبب الكتم",
        evidence="رابط الدليل أو وصف"
    )
    async def mute(
        self,
        interaction: discord.Interaction,
        user: discord.Member,
        duration: int,
        reason: str,
        evidence: str = None
    ):
        """Mute a user"""
        if not await self._check_staff_permission(interaction):
            return
        
        if user == interaction.user:
            await interaction.response.send_message(
                "❌ لا يمكنك كتم نفسك!",
                ephemeral=True
            )
            return
        
        if duration <= 0 or duration > 10080:  # Max 1 week
            await interaction.response.send_message(
                "❌ مدة الكتم يجب أن تكون بين 1 دقيقة و 7 أيام!",
                ephemeral=True
            )
            return
        
        try:
            # Apply timeout
            await user.timeout(discord.utils.utcnow() + discord.timedelta(minutes=duration), reason=reason)
            
            points = Config.get_points('MUTE')
            
            # Add points to staff member
            await self.bot.db.add_points(
                interaction.user.id,
                interaction.guild.id,
                points,
                'MUTE',
                target_user=user.id,
                reason=reason,
                evidence=evidence
            )
            
            embed = discord.Embed(
                title="🔇 تم كتم العضو",
                description=f"**العضو:** {user.mention}\n**المدة:** {duration} دقيقة\n**السبب:** {reason}\n**المسؤول:** {interaction.user.mention}",
                color=0xff6600
            )
            
            if evidence:
                embed.add_field(name="الدليل", value=evidence, inline=False)
            
            embed.add_field(name="النقاط المكتسبة", value=f"+{points} نقطة", inline=True)
            embed.set_footer(text=f"ID: {user.id}")
            
            await interaction.response.send_message(embed=embed)
            
            # Send DM to muted user
            try:
                dm_embed = discord.Embed(
                    title="🔇 تم كتمك",
                    description=f"**السيرفر:** {interaction.guild.name}\n**المدة:** {duration} دقيقة\n**السبب:** {reason}\n**المسؤول:** {interaction.user.display_name}",
                    color=0xff6600
                )
                if evidence:
                    dm_embed.add_field(name="الدليل", value=evidence, inline=False)
                
                await user.send(embed=dm_embed)
            except:
                pass
        
        except discord.Forbidden:
            await interaction.response.send_message(
                "❌ لا أملك الصلاحية لكتم هذا العضو!",
                ephemeral=True
            )
        except Exception as e:
            await interaction.response.send_message(
                f"❌ حدث خطأ: {str(e)}",
                ephemeral=True
            )
    
    @app_commands.command(name="ban", description="حظر عضو")
    @app_commands.describe(
        user="العضو المراد حظره",
        reason="سبب الحظر",
        evidence="رابط الدليل أو وصف",
        delete_messages="حذف رسائل آخر كم يوم (0-7)"
    )
    async def ban(
        self,
        interaction: discord.Interaction,
        user: discord.Member,
        reason: str,
        evidence: str = None,
        delete_messages: int = 0
    ):
        """Ban a user"""
        # Check if user has ban permission
        if not interaction.user.guild_permissions.ban_members:
            await interaction.response.send_message(
                "❌ لا تملك صلاحية حظر الأعضاء!",
                ephemeral=True
            )
            return
        
        if not await self._check_staff_permission(interaction):
            return
        
        if user == interaction.user:
            await interaction.response.send_message(
                "❌ لا يمكنك حظر نفسك!",
                ephemeral=True
            )
            return
        
        if delete_messages < 0 or delete_messages > 7:
            await interaction.response.send_message(
                "❌ عدد أيام حذف الرسائل يجب أن يكون بين 0 و 7!",
                ephemeral=True
            )
            return
        
        try:
            # Send DM before ban
            try:
                dm_embed = discord.Embed(
                    title="🔨 تم حظرك",
                    description=f"**السيرفر:** {interaction.guild.name}\n**السبب:** {reason}\n**المسؤول:** {interaction.user.display_name}",
                    color=0xff0000
                )
                if evidence:
                    dm_embed.add_field(name="الدليل", value=evidence, inline=False)
                
                await user.send(embed=dm_embed)
            except:
                pass
            
            # Ban user
            await user.ban(reason=reason, delete_message_days=delete_messages)
            
            points = Config.get_points('BAN')
            
            # Add points to staff member
            await self.bot.db.add_points(
                interaction.user.id,
                interaction.guild.id,
                points,
                'BAN',
                target_user=user.id,
                reason=reason,
                evidence=evidence
            )
            
            embed = discord.Embed(
                title="🔨 تم حظر العضو",
                description=f"**العضو:** {user.mention}\n**السبب:** {reason}\n**المسؤول:** {interaction.user.mention}",
                color=0xff0000
            )
            
            if evidence:
                embed.add_field(name="الدليل", value=evidence, inline=False)
            
            if delete_messages > 0:
                embed.add_field(name="حذف الرسائل", value=f"آخر {delete_messages} أيام", inline=True)
            
            embed.add_field(name="النقاط المكتسبة", value=f"+{points} نقطة", inline=True)
            embed.set_footer(text=f"ID: {user.id}")
            
            await interaction.response.send_message(embed=embed)
        
        except discord.Forbidden:
            await interaction.response.send_message(
                "❌ لا أملك الصلاحية لحظر هذا العضو!",
                ephemeral=True
            )
        except Exception as e:
            await interaction.response.send_message(
                f"❌ حدث خطأ: {str(e)}",
                ephemeral=True
            )
    
    @app_commands.command(name="points", description="عرض نقاط عضو")
    @app_commands.describe(user="العضو (اختياري)")
    async def points(self, interaction: discord.Interaction, user: discord.Member = None):
        """Show user points"""
        target_user = user or interaction.user
        points = await self.bot.db.get_user_points(target_user.id, interaction.guild.id)
        
        embed = discord.Embed(
            title="📊 نقاط الطاقم",
            description=f"**العضو:** {target_user.mention}\n**النقاط:** {points}",
            color=0x0099ff
        )
        embed.set_thumbnail(url=target_user.display_avatar.url)
        
        await interaction.response.send_message(embed=embed)
    
    @app_commands.command(name="leaderboard", description="عرض ترتيب النقاط")
    async def leaderboard(self, interaction: discord.Interaction):
        """Show points leaderboard"""
        leaderboard = await self.bot.db.get_leaderboard(interaction.guild.id, 10)
        
        if not leaderboard:
            await interaction.response.send_message(
                "📊 لا توجد نقاط مسجلة بعد!",
                ephemeral=True
            )
            return
        
        embed = discord.Embed(
            title="🏆 ترتيب النقاط",
            color=0xffd700
        )
        
        description = ""
        for i, (user_id, points) in enumerate(leaderboard, 1):
            user = interaction.guild.get_member(user_id)
            if user:
                medal = "🥇" if i == 1 else "🥈" if i == 2 else "🥉" if i == 3 else "📍"
                description += f"{medal} **{i}.** {user.display_name} - {points} نقطة\n"
        
        embed.description = description
        embed.set_footer(text="نظام نقاط الطاقم")
        
        await interaction.response.send_message(embed=embed)
    
    async def _check_staff_permission(self, interaction: discord.Interaction) -> bool:
        """Check if user has staff permission"""
        settings = await self.bot.db.get_guild_settings(interaction.guild.id)
        if not settings:
            await interaction.response.send_message(
                ArabicText.SYSTEM_NOT_SETUP,
                ephemeral=True
            )
            return False
        
        staff_roles = await self.bot.db.get_staff_roles(interaction.guild.id)
        user_role_ids = {role.id for role in interaction.user.roles}
        
        if not any(role_id in staff_roles for role_id in user_role_ids):
            await interaction.response.send_message(
                ArabicText.NO_PERMISSION,
                ephemeral=True
            )
            return False
        
        return True

async def setup(bot):
    await bot.add_cog(Points(bot))
