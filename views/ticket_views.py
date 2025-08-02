import discord
import asyncio
from datetime import datetime
from utils.arabic_text import ArabicText

class SimpleTicketView(discord.ui.View):
    def __init__(self, bot):
        super().__init__(timeout=None)
        self.bot = bot
    
    @discord.ui.button(label="🎫 إنشاء تذكرة", style=discord.ButtonStyle.green, custom_id="simple_create_ticket")
    async def create_ticket_simple(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Create ticket with simple one-click process"""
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
            thread_name = f"ticket-{interaction.user.id}-{datetime.now().strftime('%m%d%H%M')}"
            thread = await category.create_thread(
                name=thread_name,
                type=discord.ChannelType.private_thread if hasattr(discord.ChannelType, 'private_thread') else discord.ChannelType.public_thread
            )
            
            # Create ticket in database
            await self.bot.db.create_ticket(interaction.user.id, interaction.guild.id, thread.id)
            
            # Send initial message in ticket
            embed = discord.Embed(
                title="🎫 تذكرة دعم جديدة",
                description=f"مرحباً {interaction.user.mention}!\n\n"
                           "تم إنشاء تذكرتك بنجاح. يرجى وصف مشكلتك أو استفسارك وسيقوم فريق الدعم بالرد عليك قريباً.",
                color=0x0099ff,
                timestamp=datetime.now()
            )
            
            embed.add_field(name="👤 صاحب التذكرة", value=interaction.user.mention, inline=True)
            embed.add_field(name="🆔 رقم المستخدم", value=str(interaction.user.id), inline=True)
            embed.add_field(name="⏰ وقت الإنشاء", value=f"<t:{int(datetime.now().timestamp())}:F>", inline=False)
            embed.set_footer(text=f"رقم التذكرة: {thread.id}")
            
            # Import here to avoid circular imports
            from cogs.tickets import TicketClaimView
            view = TicketClaimView(self.bot, interaction.user.id)
            
            await thread.send(f"{interaction.user.mention}", embed=embed, view=view)
            
            # Send confirmation to user
            await interaction.response.send_message(
                f"✅ تم إنشاء تذكرتك بنجاح!\n🎫 {thread.mention}\n\nيرجى الانتقال إلى التذكرة ووصف مشكلتك.",
                ephemeral=True
            )
            
        except Exception as e:
            await interaction.response.send_message(
                f"❌ حدث خطأ في إنشاء التذكرة: {str(e)}",
                ephemeral=True
            )

class TicketInterviewView(discord.ui.View):
    def __init__(self, bot, user, guild_id):
        super().__init__(timeout=600)  # 10 minutes timeout
        self.bot = bot
        self.user = user
        self.guild_id = guild_id
        self.questions = [
            "ما هو نوع المشكلة التي تواجهها؟",
            "متى بدأت هذه المشكلة؟", 
            "هل جربت حلول سابقة؟ إذا كان كذلك، ما هي؟",
            "ما مدى إلحاح هذه المشكلة؟ (عالي/متوسط/منخفض)"
        ]
        self.answers = {}
        self.current_question = 0
        self.interview_active = False
        
    async def start_interview(self, followup):
        """Start the interactive interview process for ticket creation"""
        self.interview_active = True
        
        # Send welcome message
        embed = discord.Embed(
            title="🎫 إنشاء تذكرة دعم",
            description=f"مرحباً {self.user.mention}! سأطرح عليك بعض الأسئلة لفهم مشكلتك بشكل أفضل.\n\n"
                       "**تعليمات:**\n"
                       "• اكتب إجابتك في الدردشة\n"
                       "• يمكنك كتابة `إلغاء` لإلغاء إنشاء التذكرة\n"
                       "• يمكنك كتابة `انهاء` لإنهاء المقابلة وإنشاء التذكرة",
            color=0x0099ff
        )
        embed.set_footer(text="مهلة زمنية: 10 دقائق")
        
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
            value="اكتب إجابتك في الدردشة أدناه.",
            inline=False
        )
        
        await channel.send(embed=embed)
    
    async def on_message(self, message):
        """Handle user responses during interview"""
        if not self.interview_active:
            return
        
        if message.author.id != self.user.id or message.guild.id != self.guild_id:
            return
        
        if not isinstance(message.channel, discord.DMChannel):
            return
        
        content = message.content.strip()
        
        # Handle special commands
        if content.lower() in ["إلغاء", "cancel"]:
            await self.cancel_interview(message.channel)
            return
        elif content.lower() in ["انهاء", "finish"]:
            await self.finish_interview(message.channel)
            return
        
        # Store answer
        self.answers[self.current_question] = content
        
        # Confirm answer
        embed = discord.Embed(
            title="✅ تم حفظ الإجابة",
            description=f"**السؤال:** {self.questions[self.current_question]}\n**الإجابة:** {content}",
            color=0x00ff00
        )
        await message.channel.send(embed=embed)
        
        # Move to next question
        self.current_question += 1
        await self.ask_next_question(message.channel)
    
    async def finish_interview(self, channel):
        """Finish interview and create ticket"""
        self.interview_active = False
        self.bot.remove_listener(self.on_message, "on_message")
        
        if not self.answers:
            embed = discord.Embed(
                title="❌ لم يتم الإجابة على أي سؤال",
                description="يجب الإجابة على سؤال واحد على الأقل لإنشاء التذكرة.",
                color=0xff0000
            )
            await channel.send(embed=embed)
            return
        
        try:
            # Get settings
            settings = await self.bot.db.get_guild_settings(self.guild_id)
            if not settings or not settings.get('ticket_category'):
                await channel.send("❌ لم يتم إعداد نظام التذاكر!")
                return
            
            guild = self.bot.get_guild(self.guild_id)
            category = guild.get_channel(settings['ticket_category'])
            
            # Create thread
            thread_name = f"ticket-{self.user.id}-{datetime.now().strftime('%m%d%H%M')}"
            thread = await category.create_thread(
                name=thread_name,
                type=discord.ChannelType.private_thread if hasattr(discord.ChannelType, 'private_thread') else discord.ChannelType.public_thread
            )
            
            # Create ticket in database
            await self.bot.db.create_ticket(self.user.id, self.guild_id, thread.id)
            
            # Create ticket embed with answers
            embed = discord.Embed(
                title="🎫 تذكرة دعم جديدة",
                description=f"**صاحب التذكرة:** {self.user.mention}",
                color=0x0099ff,
                timestamp=datetime.now()
            )
            
            # Add answers as fields
            for i, (question_idx, answer) in enumerate(self.answers.items()):
                if i < 3:  # Limit to first 3 answers to avoid embed size limit
                    embed.add_field(
                        name=f"📋 {self.questions[question_idx]}",
                        value=answer[:1000] if len(answer) > 1000 else answer,
                        inline=False
                    )
            
            embed.set_footer(text=f"رقم التذكرة: {thread.id}")
            
            # Import here to avoid circular imports
            from cogs.tickets import TicketClaimView
            view = TicketClaimView(self.bot, self.user.id)
            
            await thread.send(f"{self.user.mention}", embed=embed, view=view)
            
            # Confirm to user
            embed = discord.Embed(
                title="✅ تم إنشاء التذكرة بنجاح",
                description=f"تم إنشاء تذكرتك وإرسال المعلومات إلى فريق الدعم.\n\n🎫 {thread.mention}",
                color=0x00ff00
            )
            await channel.send(embed=embed)
            
        except Exception as e:
            embed = discord.Embed(
                title="❌ خطأ في إنشاء التذكرة",
                description=f"حدث خطأ: {str(e)}",
                color=0xff0000
            )
            await channel.send(embed=embed)
    
    async def cancel_interview(self, channel):
        """Cancel the interview"""
        self.interview_active = False
        self.bot.remove_listener(self.on_message, "on_message")
        
        embed = discord.Embed(
            title="❌ تم إلغاء إنشاء التذكرة",
            description="تم إلغاء عملية إنشاء التذكرة.",
            color=0xff0000
        )
        await channel.send(embed=embed)
    
    async def interview_timeout(self):
        """Handle interview timeout"""
        await asyncio.sleep(600)  # 10 minutes
        
        if self.interview_active:
            self.interview_active = False
            self.bot.remove_listener(self.on_message, "on_message")
            
            try:
                dm_channel = await self.user.create_dm()
                embed = discord.Embed(
                    title="⏰ انتهت مهلة إنشاء التذكرة",
                    description="انتهت المهلة الزمنية لإنشاء التذكرة. يمكنك المحاولة مرة أخرى.",
                    color=0xff6b6b
                )
                await dm_channel.send(embed=embed)
            except:
                pass

class TicketInterviewPanelView(discord.ui.View):
    def __init__(self, bot):
        super().__init__(timeout=None)
        self.bot = bot
    
    @discord.ui.button(label="🎤 بدء المقابلة", style=discord.ButtonStyle.primary, custom_id="start_ticket_interview")
    async def start_interview_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Start ticket interview process"""
        # Check if user already has an active ticket
        if await self.bot.db.has_active_ticket(interaction.user.id, interaction.guild.id):
            await interaction.response.send_message(
                "❌ لديك تذكرة نشطة بالفعل! يجب إغلاقها أولاً قبل إنشاء تذكرة جديدة.",
                ephemeral=True
            )
            return
        
        # Start interview in DM
        try:
            view = TicketInterviewView(self.bot, interaction.user, interaction.guild.id)
            
            # Send initial response
            embed = discord.Embed(
                title="🎤 بدء المقابلة التفاعلية",
                description="تم إرسال المقابلة إلى رسائلك الخاصة.\nيرجى التحقق من صندوق الرسائل الخاص بك والرد على الأسئلة.",
                color=0x0099ff
            )
            
            await interaction.response.send_message(embed=embed, ephemeral=True)
            
            # Start interview in DM
            await view.start_interview(interaction.followup)
            
        except discord.Forbidden:
            # If can't send DM, show error
            await interaction.response.send_message(
                "❌ لا يمكنني إرسال رسائل خاصة إليك!\nيرجى فتح الرسائل الخاصة من أعضاء السيرفر والمحاولة مرة أخرى.",
                ephemeral=True
            )
        except Exception as e:
            await interaction.response.send_message(
                f"❌ حدث خطأ في بدء المقابلة: {str(e)}",
                ephemeral=True
            )