import discord
import asyncio
from datetime import datetime
from utils.arabic_text import ArabicText

class TicketEmbedView(discord.ui.View):
    def __init__(self, bot):
        super().__init__(timeout=None)
        self.bot = bot
    
    @discord.ui.button(label="📧 افتح تكت", style=discord.ButtonStyle.red, custom_id="open_ticket_embed")
    async def open_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Open ticket with professional embed style"""
        # Check if user already has an active ticket
        if await self.bot.db.has_active_ticket(interaction.user.id, interaction.guild.id):
            await interaction.response.send_message(
                "❌ لديك تذكرة نشطة بالفعل! يجب إغلاقها أولاً قبل فتح تذكرة جديدة.",
                ephemeral=True
            )
            return
        
        # Get ticket settings
        settings = await self.bot.db.get_guild_settings(interaction.guild.id)
        if not settings or not settings.get('ticket_category'):
            await interaction.response.send_message(
                "❌ لم يتم إعداد نظام التذاكر! يرجى التواصل مع الإدارة.",
                ephemeral=True
            )
            return
        
        try:
            # Get category
            category = interaction.guild.get_channel(settings['ticket_category'])
            if not category or not isinstance(category, discord.CategoryChannel):
                await interaction.response.send_message(
                    "❌ فئة التذاكر غير صحيحة! يرجى التواصل مع الإدارة.",
                    ephemeral=True
                )
                return
            
            # Create thread immediately
            thread_name = f"ticket-{interaction.user.display_name}-{datetime.now().strftime('%m%d%H%M')}"
            thread = await category.create_thread(
                name=thread_name,
                type=discord.ChannelType.private_thread if hasattr(discord.ChannelType, 'private_thread') else discord.ChannelType.public_thread
            )
            
            # Create ticket in database
            await self.bot.db.create_ticket(interaction.user.id, interaction.guild.id, thread.id)
            
            # Send professional ticket embed
            embed = discord.Embed(
                title="🎫 تذكرة دعم فني",
                description=f"مرحباً {interaction.user.mention} 👋\n\n"
                           "تم إنشاء تذكرتك بنجاح! فريق الدعم الفني سيكون معك قريباً.\n"
                           "يرجى وصف مشكلتك بالتفصيل حتى نتمكن من مساعدتك بأفضل شكل ممكن.",
                color=0xff4444
            )
            
            embed.add_field(
                name="📋 معلومات التذكرة", 
                value=f"**المستخدم:** {interaction.user.mention}\n"
                      f"**التاريخ:** <t:{int(datetime.now().timestamp())}:F>\n"
                      f"**الحالة:** 🟢 نشطة",
                inline=True
            )
            
            embed.add_field(
                name="⏱️ أوقات الاستجابة المتوقعة",
                value="🔴 **مستعجل:** خلال 30 دقيقة\n"
                      "🟡 **عادي:** خلال ساعتين\n" 
                      "🟢 **غير مستعجل:** خلال 12 ساعة",
                inline=True
            )
            
            embed.add_field(
                name="📞 كيفية التواصل",
                value="• اكتب رسالتك هنا في هذه القناة\n"
                      "• سيتم الرد عليك من قبل فريق الدعم\n"
                      "• لإغلاق التذكرة اكتب `!close`",
                inline=False
            )
            
            embed.set_footer(
                text=f"رقم التذكرة: {thread.id} • فريق الدعم الفني",
                icon_url=interaction.guild.icon.url if interaction.guild.icon else None
            )
            embed.set_thumbnail(url=interaction.user.avatar.url if interaction.user.avatar else interaction.user.default_avatar.url)
            
            # Import here to avoid circular imports
            from cogs.tickets import TicketClaimView
            view = TicketClaimView(self.bot, interaction.user.id)
            
            await thread.send(embed=embed, view=view)
            
            # Send confirmation to user
            confirm_embed = discord.Embed(
                title="✅ تم فتح التذكرة بنجاح",
                description=f"تم إنشاء تذكرتك في {thread.mention}\n\n"
                           "يرجى الانتقال إلى القناة ووصف مشكلتك بالتفصيل.",
                color=0x00ff00
            )
            
            await interaction.response.send_message(embed=confirm_embed, ephemeral=True)
            
        except Exception as e:
            await interaction.response.send_message(
                f"❌ حدث خطأ في فتح التذكرة: {str(e)}",
                ephemeral=True
            )

class CustomTicketView(discord.ui.View):
    def __init__(self, bot, button_text: str = "📧 افتح تكت", button_style: discord.ButtonStyle = discord.ButtonStyle.red):
        super().__init__(timeout=None)
        self.bot = bot
        
        # Create custom button
        self.ticket_button = discord.ui.Button(
            label=button_text,
            style=button_style,
            custom_id="custom_open_ticket"
        )
        self.ticket_button.callback = self.open_custom_ticket
        self.add_item(self.ticket_button)
    
    async def open_custom_ticket(self, interaction: discord.Interaction):
        """Open ticket with custom styling"""
        # Check if user already has an active ticket
        if await self.bot.db.has_active_ticket(interaction.user.id, interaction.guild.id):
            await interaction.response.send_message(
                "❌ لديك تذكرة نشطة بالفعل! يجب إغلاقها أولاً قبل فتح تذكرة جديدة.",
                ephemeral=True
            )
            return
        
        # Get ticket settings
        settings = await self.bot.db.get_guild_settings(interaction.guild.id)
        if not settings or not settings.get('ticket_category'):
            await interaction.response.send_message(
                "❌ لم يتم إعداد نظام التذاكر! يرجى التواصل مع الإدارة.",
                ephemeral=True
            )
            return
        
        try:
            # Get category
            category = interaction.guild.get_channel(settings['ticket_category'])
            if not category or not isinstance(category, discord.CategoryChannel):
                await interaction.response.send_message(
                    "❌ فئة التذاكر غير صحيحة! يرجى التواصل مع الإدارة.",
                    ephemeral=True
                )
                return
            
            # Create thread immediately
            thread_name = f"ticket-{interaction.user.display_name}-{datetime.now().strftime('%m%d%H%M')}"
            thread = await category.create_thread(
                name=thread_name,
                type=discord.ChannelType.private_thread if hasattr(discord.ChannelType, 'private_thread') else discord.ChannelType.public_thread
            )
            
            # Create ticket in database
            await self.bot.db.create_ticket(interaction.user.id, interaction.guild.id, thread.id)
            
            # Send professional ticket embed
            embed = discord.Embed(
                title="🎫 تذكرة دعم فني",
                description=f"مرحباً {interaction.user.mention} 👋\n\n"
                           "تم إنشاء تذكرتك بنجاح! فريق الدعم الفني سيكون معك قريباً.\n"
                           "يرجى وصف مشكلتك بالتفصيل حتى نتمكن من مساعدتك بأفضل شكل ممكن.",
                color=0xff4444
            )
            
            embed.add_field(
                name="📋 معلومات التذكرة", 
                value=f"**المستخدم:** {interaction.user.mention}\n"
                      f"**التاريخ:** <t:{int(datetime.now().timestamp())}:F>\n"
                      f"**الحالة:** 🟢 نشطة",
                inline=True
            )
            
            embed.add_field(
                name="⏱️ أوقات الاستجابة المتوقعة",
                value="🔴 **مستعجل:** خلال 30 دقيقة\n"
                      "🟡 **عادي:** خلال ساعتين\n" 
                      "🟢 **غير مستعجل:** خلال 12 ساعة",
                inline=True
            )
            
            embed.add_field(
                name="📞 كيفية التواصل",
                value="• اكتب رسالتك هنا في هذه القناة\n"
                      "• سيتم الرد عليك من قبل فريق الدعم\n"
                      "• لإغلاق التذكرة اكتب `!close`",
                inline=False
            )
            
            embed.set_footer(
                text=f"رقم التذكرة: {thread.id} • فريق الدعم الفني",
                icon_url=interaction.guild.icon.url if interaction.guild.icon else None
            )
            embed.set_thumbnail(url=interaction.user.avatar.url if interaction.user.avatar else interaction.user.default_avatar.url)
            
            # Import here to avoid circular imports
            from cogs.tickets import TicketClaimView
            view = TicketClaimView(self.bot, interaction.user.id)
            
            await thread.send(embed=embed, view=view)
            
            # Send confirmation to user
            confirm_embed = discord.Embed(
                title="✅ تم فتح التذكرة بنجاح",
                description=f"تم إنشاء تذكرتك في {thread.mention}\n\n"
                           "يرجى الانتقال إلى القناة ووصف مشكلتك بالتفصيل.",
                color=0x00ff00
            )
            
            await interaction.response.send_message(embed=confirm_embed, ephemeral=True)
            
        except Exception as e:
            await interaction.response.send_message(
                f"❌ حدث خطأ في فتح التذكرة: {str(e)}",
                ephemeral=True
            )