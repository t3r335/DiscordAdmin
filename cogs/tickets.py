import discord
from discord.ext import commands
from discord import app_commands
import asyncio
from utils.arabic_text import ArabicText
from config import Config
from datetime import datetime
import json

class Tickets(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
    
    @commands.Cog.listener()
    async def on_thread_create(self, thread):
        """Handle new ticket creation"""
        # Check if this is a ticket thread
        if not thread.name.startswith("ticket-"):
            return
        
        # Extract user ID from thread name if possible
        try:
            user_id = int(thread.name.split("-")[1])
        except (IndexError, ValueError):
            return
        
        # Check if user already has an active ticket - only allow one
        if await self.bot.db.has_active_ticket(user_id, thread.guild.id):
            embed = discord.Embed(
                title="❌ لديك تذكرة نشطة بالفعل",
                description="يجب إغلاق التذكرة الحالية قبل فتح تذكرة جديدة",
                color=0xff0000
            )
            await thread.send(embed=embed)
            # Close this thread after 5 seconds
            await asyncio.sleep(5)
            await thread.delete()
            return
        
        # Create ticket in database
        await self.bot.db.create_ticket(user_id, thread.guild.id, thread.id)
        
        # Send ticket claim message
        embed = discord.Embed(
            title="🎫 تذكرة جديدة",
            description=f"تذكرة من <@{user_id}>\nيمكن لأعضاء الطاقم استلام هذه التذكرة للحصول على نقاط",
            color=0x0099ff
        )
        
        view = TicketClaimView(self.bot, user_id)
        await thread.send(embed=embed, view=view)
    
    @commands.Cog.listener()
    async def on_thread_delete(self, thread):
        """Handle ticket closure"""
        # Remove from active tickets when thread is deleted
        if thread.name.startswith("ticket-"):
            try:
                user_id = int(thread.name.split("-")[1])
                await self.bot.db.close_ticket(user_id, thread.guild.id)
            except (IndexError, ValueError):
                pass
    
    @app_commands.command(name="close_ticket", description="إغلاق التذكرة")
    async def close_ticket(self, interaction: discord.Interaction):
        """Close current ticket"""
        # Check if this is a ticket thread
        if not isinstance(interaction.channel, discord.Thread) or not interaction.channel.name.startswith("ticket-"):
            await interaction.response.send_message(
                "❌ هذا الأمر يعمل فقط في التذاكر!",
                ephemeral=True
            )
            return
        
        # Check staff permission
        if not await self._check_staff_permission(interaction):
            return
        
        try:
            user_id = int(interaction.channel.name.split("-")[1])
            await self.bot.db.close_ticket(user_id, interaction.guild.id)
            
            embed = discord.Embed(
                title="🔒 تم إغلاق التذكرة",
                description=f"تم إغلاق التذكرة بواسطة {interaction.user.mention}",
                color=0xff0000
            )
            
            await interaction.response.send_message(embed=embed)
            
            # Delete thread after short delay
            await asyncio.sleep(5)
            await interaction.channel.delete()
            
        except Exception as e:
            await interaction.response.send_message(
                f"❌ حدث خطأ في إغلاق التذكرة: {str(e)}",
                ephemeral=True
            )
    
    @app_commands.command(name="ticket_info", description="معلومات التذكرة")
    async def ticket_info(self, interaction: discord.Interaction):
        """Show ticket information"""
        if not isinstance(interaction.channel, discord.Thread) or not interaction.channel.name.startswith("ticket-"):
            await interaction.response.send_message(
                "❌ هذا الأمر يعمل فقط في التذاكر!",
                ephemeral=True
            )
            return
        
        try:
            user_id = int(interaction.channel.name.split("-")[1])
            ticket_info = await self.bot.db.get_ticket_info(user_id, interaction.guild.id)
            
            if not ticket_info:
                await interaction.response.send_message(
                    "❌ لم يتم العثور على معلومات التذكرة!",
                    ephemeral=True
                )
                return
            
            user = interaction.guild.get_member(user_id)
            claimed_by = None
            if ticket_info['claimed_by']:
                claimed_by = interaction.guild.get_member(ticket_info['claimed_by'])
            
            embed = discord.Embed(
                title="🎫 معلومات التذكرة",
                color=0x0099ff
            )
            
            embed.add_field(
                name="صاحب التذكرة",
                value=user.mention if user else f"<@{user_id}>",
                inline=True
            )
            
            embed.add_field(
                name="حالة الاستلام",
                value=claimed_by.mention if claimed_by else "غير مستلمة",
                inline=True
            )
            
            embed.add_field(
                name="تاريخ الإنشاء",
                value=f"<t:{int(ticket_info['created_at'].timestamp())}:F>",
                inline=False
            )
            
            await interaction.response.send_message(embed=embed)
            
        except Exception as e:
            await interaction.response.send_message(
                f"❌ حدث خطأ: {str(e)}",
                ephemeral=True
            )
    
    @app_commands.command(name="create_ticket", description="إنشاء تذكرة دعم جديدة")
    @app_commands.describe(
        موضوع="موضوع التذكرة",
        وصف="وصف المشكلة أو الطلب",
        الأولوية="أولوية التذكرة"
    )
    @app_commands.choices(الأولوية=[
        app_commands.Choice(name="🔴 عالية", value="high"),
        app_commands.Choice(name="🟡 متوسطة", value="medium"),
        app_commands.Choice(name="🟢 منخفضة", value="low")
    ])
    async def create_ticket(self, interaction: discord.Interaction, موضوع: str, وصف: str = None, الأولوية: str = "medium"):
        """Create a new support ticket"""
        # Check if user already has an active ticket
        if await self.bot.db.has_active_ticket(interaction.user.id, interaction.guild.id):
            await interaction.response.send_message(
                "❌ لديك تذكرة نشطة بالفعل! يجب إغلاقها أولاً قبل إنشاء تذكرة جديدة.",
                ephemeral=True
            )
            return
        
        # Get ticket settings
        settings = await self.bot.db.get_guild_settings(interaction.guild.id)
        if not settings or not settings.get('ticket_category'):
            await interaction.response.send_message(
                "❌ لم يتم إعداد نظام التذاكر! يرجى استخدام `/setup_tickets` أولاً.",
                ephemeral=True
            )
            return
        
        try:
            # Get category
            category = interaction.guild.get_channel(settings['ticket_category'])
            if not category or not isinstance(category, discord.CategoryChannel):
                await interaction.response.send_message(
                    "❌ فئة التذاكر غير صحيحة! يرجى إعادة الإعداد.",
                    ephemeral=True
                )
                return
            
            # Priority emojis
            priority_emojis = {"high": "🔴", "medium": "🟡", "low": "🟢"}
            priority_names = {"high": "عالية", "medium": "متوسطة", "low": "منخفضة"}
            
            # Create thread
            thread_name = f"ticket-{interaction.user.id}-{datetime.now().strftime('%m%d')}"
            thread = await category.create_thread(
                name=thread_name,
                type=discord.ChannelType.private_thread if hasattr(discord.ChannelType, 'private_thread') else discord.ChannelType.public_thread
            )
            
            # Create ticket in database
            await self.bot.db.create_ticket(interaction.user.id, interaction.guild.id, thread.id)
            
            # Send initial message
            embed = discord.Embed(
                title=f"🎫 تذكرة دعم جديدة {priority_emojis[الأولوية]}",
                description=f"**الموضوع:** {موضوع}\n**الأولوية:** {priority_names[الأولوية]}",
                color=0x0099ff,
                timestamp=datetime.now()
            )
            
            if وصف:
                embed.add_field(name="📋 الوصف", value=وصف, inline=False)
            
            embed.add_field(name="👤 صاحب التذكرة", value=interaction.user.mention, inline=True)
            embed.add_field(name="🆔 رقم المستخدم", value=str(interaction.user.id), inline=True)
            embed.set_footer(text=f"رقم التذكرة: {thread.id}")
            
            # Add claim button
            view = TicketClaimView(self.bot, interaction.user.id)
            await thread.send(f"{interaction.user.mention}", embed=embed, view=view)
            
            # Confirm to user
            await interaction.response.send_message(
                f"✅ تم إنشاء تذكرتك بنجاح!\n🎫 {thread.mention}",
                ephemeral=True
            )
            
        except Exception as e:
            await interaction.response.send_message(
                f"❌ حدث خطأ في إنشاء التذكرة: {str(e)}",
                ephemeral=True
            )
    
    @app_commands.command(name="setup_tickets", description="إعداد نظام التذاكر")
    @app_commands.describe(
        فئة_التذاكر="الفئة التي ستحتوي على التذاكر"
    )
    async def setup_tickets(self, interaction: discord.Interaction, فئة_التذاكر: discord.CategoryChannel):
        """Setup ticket system"""
        # Check permissions
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message(
                ArabicText.NO_PERMISSION,
                ephemeral=True
            )
            return
        
        # Update settings
        await self.bot.db.update_guild_setting(interaction.guild.id, 'ticket_category', فئة_التذاكر.id)
        
        embed = discord.Embed(
            title="✅ تم إعداد نظام التذاكر",
            description=f"**فئة التذاكر:** {فئة_التذاكر.mention}\n\n"
                       "**الأوامر المتاحة:**\n"
                       "• `/create_ticket` - إنشاء تذكرة جديدة\n"
                       "• `/close_ticket` - إغلاق التذكرة (للطاقم)\n"
                       "• `/ticket_info` - معلومات التذكرة\n"
                       "• `/ticket_stats` - إحصائيات التذاكر",
            color=0x00ff00
        )
        
        await interaction.response.send_message(embed=embed)
    
    @app_commands.command(name="ticket_stats", description="إحصائيات التذاكر")
    async def ticket_stats(self, interaction: discord.Interaction):
        """Show ticket statistics"""
        # Check staff permission
        if not await self._check_staff_permission(interaction):
            return
        
        try:
            stats = await self.bot.db.get_ticket_stats(interaction.guild.id)
            
            embed = discord.Embed(
                title="📊 إحصائيات التذاكر",
                color=0x0099ff,
                timestamp=datetime.now()
            )
            
            embed.add_field(
                name="🎫 التذاكر النشطة",
                value=str(stats.get('active_tickets', 0)),
                inline=True
            )
            
            embed.add_field(
                name="✅ التذاكر المغلقة",
                value=str(stats.get('closed_tickets', 0)),
                inline=True
            )
            
            embed.add_field(
                name="📈 إجمالي التذاكر",
                value=str(stats.get('total_tickets', 0)),
                inline=True
            )
            
            # Top staff members by tickets handled
            top_staff = stats.get('top_staff', [])
            if top_staff:
                staff_list = []
                for i, (user_id, count) in enumerate(top_staff[:5], 1):
                    user = interaction.guild.get_member(user_id)
                    name = user.display_name if user else f"Unknown ({user_id})"
                    staff_list.append(f"{i}. {name}: {count} تذكرة")
                
                embed.add_field(
                    name="🏆 أكثر الطاقم نشاطاً",
                    value="\n".join(staff_list) if staff_list else "لا يوجد",
                    inline=False
                )
            
            await interaction.response.send_message(embed=embed)
            
        except Exception as e:
            await interaction.response.send_message(
                f"❌ حدث خطأ: {str(e)}",
                ephemeral=True
            )
    
    @app_commands.command(name="ticket_panel", description="إنشاء لوحة إنشاء التذاكر")
    @app_commands.describe(
        القناة="القناة التي ستحتوي على لوحة التذاكر"
    )
    async def ticket_panel(self, interaction: discord.Interaction, القناة: discord.TextChannel = None):
        """Create ticket creation panel"""
        # Check permissions
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message(
                ArabicText.NO_PERMISSION,
                ephemeral=True
            )
            return
        
        # Check if ticket system is set up
        settings = await self.bot.db.get_guild_settings(interaction.guild.id)
        if not settings or not settings.get('ticket_category'):
            await interaction.response.send_message(
                "❌ يجب إعداد نظام التذاكر أولاً باستخدام `/setup_tickets`",
                ephemeral=True
            )
            return
        
        channel = القناة or interaction.channel
        
        # Create ticket panel embed
        embed = discord.Embed(
            title="🎫 نظام التذاكر",
            description="مرحباً بك في نظام الدعم الفني!\n\n"
                       "انقר على الزر أدناه لإنشاء تذكرة دعم جديدة.\n"
                       "سيتم إنشاء قناة خاصة لك للتحدث مع فريق الدعم.",
            color=0x0099ff
        )
        
        embed.add_field(
            name="📋 كيفية الاستخدام",
            value="• انقر على **إنشاء تذكرة**\n"
                  "• اختر نوع المشكلة\n"
                  "• اكتب وصف مفصل\n"
                  "• انتظر رد فريق الدعم",
            inline=False
        )
        
        embed.add_field(
            name="⚡ أوقات الاستجابة",
            value="• أولوية عالية: خلال ساعة\n"
                  "• أولوية متوسطة: خلال 6 ساعات\n"
                  "• أولوية منخفضة: خلال 24 ساعة",
            inline=False
        )
        
        embed.set_footer(text="فريق الدعم متاح 24/7")
        
        # Create view with ticket creation button
        view = TicketPanelView(self.bot)
        
        await channel.send(embed=embed, view=view)
        
        await interaction.response.send_message(
            f"✅ تم إنشاء لوحة التذاكر في {channel.mention}",
            ephemeral=True
        )
    
    @app_commands.command(name="simple_ticket_panel", description="إنشاء لوحة تذاكر بسيطة - زر واحد فقط")
    @app_commands.describe(
        القناة="القناة التي ستحتوي على لوحة التذاكر"
    )
    async def simple_ticket_panel(self, interaction: discord.Interaction, القناة: discord.TextChannel = None):
        """Create simple ticket creation panel - one button only"""
        # Check permissions
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message(
                ArabicText.NO_PERMISSION,
                ephemeral=True
            )
            return
        
        # Check if ticket system is set up
        settings = await self.bot.db.get_guild_settings(interaction.guild.id)
        if not settings or not settings.get('ticket_category'):
            await interaction.response.send_message(
                "❌ يجب إعداد نظام التذاكر أولاً باستخدام `/setup_tickets`",
                ephemeral=True
            )
            return
        
        channel = القناة or interaction.channel
        
        # Create simple ticket panel embed
        embed = discord.Embed(
            title="🎫 نظام التذاكر السريع",
            description="هل تحتاج مساعدة أو لديك مشكلة؟\n\n"
                       "انقر على الزر أدناه وسيتم إنشاء تذكرة خاصة بك فوراً!\n"
                       "بسيط وسريع - بدون تعقيدات.",
            color=0x00ff88
        )
        
        embed.add_field(
            name="⚡ سهل وسريع",
            value="🔹 اضغط على الزر\n"
                  "🔹 ستفتح لك قناة خاصة\n"
                  "🔹 اكتب مشكلتك\n"
                  "🔹 فريق الدعم سيساعدك!",
            inline=False
        )
        
        embed.set_footer(text="نحن هنا لمساعدتك دائماً!")
        
        # Create simple view
        from views.ticket_views import SimpleTicketView
        view = SimpleTicketView(self.bot)
        
        await channel.send(embed=embed, view=view)
        
        await interaction.response.send_message(
            f"✅ تم إنشاء لوحة التذاكر البسيطة في {channel.mention}",
            ephemeral=True
        )
    
    @app_commands.command(name="ticket_embed", description="إنشاء لوحة تذاكر احترافية مثل الصورة")
    @app_commands.describe(
        القناة="القناة التي ستحتوي على لوحة التذاكر"
    )
    async def ticket_embed(self, interaction: discord.Interaction, القناة: discord.TextChannel = None):
        """Create professional ticket embed like in the image"""
        # Check permissions
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message(
                ArabicText.NO_PERMISSION,
                ephemeral=True
            )
            return
        
        # Check if ticket system is set up
        settings = await self.bot.db.get_guild_settings(interaction.guild.id)
        if not settings or not settings.get('ticket_category'):
            await interaction.response.send_message(
                "❌ يجب إعداد نظام التذاكر أولاً باستخدام `/setup_tickets`",
                ephemeral=True
            )
            return
        
        channel = القناة or interaction.channel
        
        # Create professional ticket embed similar to the image
        embed = discord.Embed(color=0x2b2d31)  # Discord dark theme color
        
        # Main content exactly like the image
        content = (
            "🔸 كافة البيانات الحساسة - لا تمط\n"
            "🔸 لمعلومات الشخصية.\n\n"
            "🔹 طبقة غير المشروعة - مثل المال أو\n\n"
            "🔹 معلومات خاطئة - احرص على دقة\n\n"
            "🔸 السيونات المخصصة - لا تكتب طلبات\n"
            "🔸 الدعم في القنوات العامة.\n\n"
            "🔹 احترم قرارات الفريق - لا نتاقشها بلا سبب.\n\n"
            "🔹 لا تستعمل البوتات - ممنوع أي ألعاب أو استغلال\n"
            "🔹 غير قانوني.\n\n"
            "🔹 التزم بالتحديثات - القوانين قابلة للتعيين تابع\n"
            "🔹 المستجدات."
        )
        
        embed.description = content
        
        # Add the warning message
        embed.add_field(
            name="🚨 مخالفة القوانين = تحذير أو حظر! 🚨",
            value="",
            inline=False
        )
        
        # Add image placeholder (you can replace with actual server image)
        embed.set_image(url="https://via.placeholder.com/400x200/ff4444/ffffff?text=Server+Rules")
        
        # Footer
        embed.set_footer(
            text="Powered by ticketsbot.cloud",
            icon_url="https://cdn.discordapp.com/emojis/123456789.png"  # Replace with actual bot icon
        )
        
        # Create view with red ticket button
        from views.ticket_embed_views import TicketEmbedView
        view = TicketEmbedView(self.bot)
        
        await channel.send(embed=embed, view=view)
        
        await interaction.response.send_message(
            f"✅ تم إنشاء لوحة التذاكر الاحترافية في {channel.mention}",
            ephemeral=True
        )
    
    @app_commands.command(name="custom_ticket_panel", description="إنشاء لوحة تذاكر مخصصة - اختر الألوان والصورة والنص")
    @app_commands.describe(
        القناة="القناة التي ستحتوي على لوحة التذاكر",
        لون_الامبد="لون الـ embed (مثال: #ff0000 أو red)",
        لون_الزر="لون زر التذكرة (red, green, blue, grey)",
        نص_الزر="نص الزر (مثال: افتح تكت)",
        عنوان_الامبد="عنوان الـ embed",
        وصف_الامبد="وصف الـ embed",
        رابط_الصورة="رابط الصورة (اختياري)",
        نص_الفوتر="نص أسفل الـ embed (اختياري)"
    )
    async def custom_ticket_panel(
        self, 
        interaction: discord.Interaction, 
        القناة: discord.TextChannel = None,
        لون_الامبد: str = "#2b2d31",
        لون_الزر: str = "red", 
        نص_الزر: str = "📧 افتح تكت",
        عنوان_الامبد: str = "نظام التذاكر",
        وصف_الامبد: str = "مرحباً بك في نظام الدعم الفني!",
        رابط_الصورة: str = None,
        نص_الفوتر: str = "فريق الدعم الفني"
    ):
        """Create fully customizable ticket panel"""
        # Check permissions
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message(
                ArabicText.NO_PERMISSION,
                ephemeral=True
            )
            return
        
        # Check if ticket system is set up
        settings = await self.bot.db.get_guild_settings(interaction.guild.id)
        if not settings or not settings.get('ticket_category'):
            await interaction.response.send_message(
                "❌ يجب إعداد نظام التذاكر أولاً باستخدام `/setup_tickets`",
                ephemeral=True
            )
            return
        
        channel = القناة or interaction.channel
        
        # Parse color
        try:
            if لون_الامبد.startswith('#'):
                color = int(لون_الامبد[1:], 16)
            elif لون_الامبد.lower() == 'red':
                color = 0xff0000
            elif لون_الامبد.lower() == 'green':
                color = 0x00ff00
            elif لون_الامبد.lower() == 'blue':
                color = 0x0000ff
            elif لون_الامبد.lower() == 'yellow':
                color = 0xffff00
            elif لون_الامبد.lower() == 'purple':
                color = 0x800080
            elif لون_الامبد.lower() == 'orange':
                color = 0xffa500
            else:
                color = int(لون_الامبد, 16)
        except:
            color = 0x2b2d31
        
        # Parse button style
        button_styles = {
            'red': discord.ButtonStyle.red,
            'green': discord.ButtonStyle.green,
            'blue': discord.ButtonStyle.primary,
            'grey': discord.ButtonStyle.secondary,
            'gray': discord.ButtonStyle.secondary
        }
        button_style = button_styles.get(لون_الزر.lower(), discord.ButtonStyle.red)
        
        # Create custom embed
        embed = discord.Embed(
            title=عنوان_الامبد,
            description=وصف_الامبد,
            color=color
        )
        
        if رابط_الصورة:
            try:
                embed.set_image(url=رابط_الصورة)
            except:
                pass
        
        if نص_الفوتر:
            embed.set_footer(text=نص_الفوتر)
        
        # Create custom view
        from views.ticket_embed_views import CustomTicketView
        view = CustomTicketView(self.bot, نص_الزر, button_style)
        
        await channel.send(embed=embed, view=view)
        
        await interaction.response.send_message(
            f"✅ تم إنشاء لوحة التذاكر المخصصة في {channel.mention}\n"
            f"🎨 لون الـ embed: {لون_الامبد}\n"
            f"🔘 لون الزر: {لون_الزر}\n"
            f"📝 نص الزر: {نص_الزر}",
            ephemeral=True
        )
    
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

class TicketClaimView(discord.ui.View):
    def __init__(self, bot, ticket_user_id):
        super().__init__(timeout=None)
        self.bot = bot
        self.ticket_user_id = ticket_user_id
    
    @discord.ui.button(label="🎯 استلام التذكرة", style=discord.ButtonStyle.green)
    async def claim_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        # Check if user is staff
        settings = await self.bot.db.get_guild_settings(interaction.guild.id)
        if not settings:
            await interaction.response.send_message(
                ArabicText.SYSTEM_NOT_SETUP,
                ephemeral=True
            )
            return
        
        staff_roles = await self.bot.db.get_staff_roles(interaction.guild.id)
        user_role_ids = {role.id for role in interaction.user.roles}
        
        if not any(role_id in staff_roles for role_id in user_role_ids):
            await interaction.response.send_message(
                ArabicText.NO_PERMISSION,
                ephemeral=True
            )
            return
        
        # Check if user is trying to claim their own ticket
        if interaction.user.id == self.ticket_user_id:
            await interaction.response.send_message(
                "❌ لا يمكنك استلام تذكرتك الخاصة!",
                ephemeral=True
            )
            return
        
        # Check if user has active ticket - cannot claim if they have one
        if await self.bot.db.has_active_ticket(interaction.user.id, interaction.guild.id):
            await interaction.response.send_message(
                "❌ لديك تذكرة نشطة بالفعل! أغلقها أولاً قبل استلام تذكرة جديدة.",
                ephemeral=True
            )
            return
        
        # Try to claim ticket
        success = await self.bot.db.claim_ticket(
            self.ticket_user_id,
            interaction.guild.id,
            interaction.user.id
        )
        
        if not success:
            await interaction.response.send_message(
                "❌ التذكرة مستلمة بالفعل أو غير موجودة!",
                ephemeral=True
            )
            return
        
        # Award points
        points = Config.get_points('TICKET_CLAIM')
        await self.bot.db.add_points(
            interaction.user.id,
            interaction.guild.id,
            points,
            'TICKET_CLAIM',
            target_user=self.ticket_user_id,
            reason="استلام تذكرة"
        )
        
        # Update embed
        embed = discord.Embed(
            title="✅ تم استلام التذكرة",
            description=f"تم استلام التذكرة بواسطة {interaction.user.mention}\nالنقاط المكتسبة: +{points}",
            color=0x00ff00
        )
        
        # Disable button
        button.disabled = True
        button.label = f"مستلمة بواسطة {interaction.user.display_name}"
        button.style = discord.ButtonStyle.grey
        
        await interaction.response.edit_message(embed=embed, view=self)

class TicketPanelView(discord.ui.View):
    def __init__(self, bot):
        super().__init__(timeout=None)
        self.bot = bot
    
    @discord.ui.button(label="📋 إنشاء تذكرة", style=discord.ButtonStyle.green, custom_id="create_ticket_btn")
    async def create_ticket_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Create ticket via button click"""
        # Check if user already has an active ticket
        if await self.bot.db.has_active_ticket(interaction.user.id, interaction.guild.id):
            await interaction.response.send_message(
                "❌ لديك تذكرة نشطة بالفعل! يجب إغلاقها أولاً قبل إنشاء تذكرة جديدة.",
                ephemeral=True
            )
            return
        
        # Show ticket creation modal
        modal = TicketCreationModal(self.bot)
        await interaction.response.send_modal(modal)

class TicketCreationModal(discord.ui.Modal, title="إنشاء تذكرة دعم"):
    def __init__(self, bot):
        super().__init__()
        self.bot = bot
    
    subject = discord.ui.TextInput(
        label="موضوع التذكرة",
        placeholder="اكتب موضوع التذكرة...",
        max_length=100,
        required=True
    )
    
    description = discord.ui.TextInput(
        label="وصف المشكلة",
        placeholder="اكتب وصفاً مفصلاً للمشكلة أو الطلب...",
        style=discord.TextStyle.paragraph,
        max_length=1000,
        required=False
    )
    
    priority = discord.ui.TextInput(
        label="الأولوية (عالية/متوسطة/منخفضة)",
        placeholder="متوسطة",
        max_length=20,
        required=False
    )
    
    async def on_submit(self, interaction: discord.Interaction):
        # Validate priority
        priority_map = {
            "عالية": "high", "high": "high", "عالي": "high",
            "متوسطة": "medium", "medium": "medium", "متوسط": "medium",
            "منخفضة": "low", "low": "low", "منخفض": "low"
        }
        
        priority_value = priority_map.get(self.priority.value.lower().strip(), "medium")
        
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
            
            # Priority emojis
            priority_emojis = {"high": "🔴", "medium": "🟡", "low": "🟢"}
            priority_names = {"high": "عالية", "medium": "متوسطة", "low": "منخفضة"}
            
            # Create thread
            thread_name = f"ticket-{interaction.user.id}-{datetime.now().strftime('%m%d')}"
            thread = await category.create_thread(
                name=thread_name,
                type=discord.ChannelType.private_thread if hasattr(discord.ChannelType, 'private_thread') else discord.ChannelType.public_thread
            )
            
            # Create ticket in database
            await self.bot.db.create_ticket(interaction.user.id, interaction.guild.id, thread.id)
            
            # Send initial message
            embed = discord.Embed(
                title=f"🎫 تذكرة دعم جديدة {priority_emojis[priority_value]}",
                description=f"**الموضوع:** {self.subject.value}\n**الأولوية:** {priority_names[priority_value]}",
                color=0x0099ff,
                timestamp=datetime.now()
            )
            
            if self.description.value:
                embed.add_field(name="📋 الوصف", value=self.description.value, inline=False)
            
            embed.add_field(name="👤 صاحب التذكرة", value=interaction.user.mention, inline=True)
            embed.add_field(name="🆔 رقم المستخدم", value=str(interaction.user.id), inline=True)
            embed.set_footer(text=f"رقم التذكرة: {thread.id}")
            
            # Add claim button
            view = TicketClaimView(self.bot, interaction.user.id)
            await thread.send(f"{interaction.user.mention}", embed=embed, view=view)
            
            # Confirm to user
            await interaction.response.send_message(
                f"✅ تم إنشاء تذكرتك بنجاح!\n🎫 {thread.mention}",
                ephemeral=True
            )
            
        except Exception as e:
            await interaction.response.send_message(
                f"❌ حدث خطأ في إنشاء التذكرة: {str(e)}",
                ephemeral=True
            )

async def setup(bot):
    await bot.add_cog(Tickets(bot))
