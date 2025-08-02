import discord
from discord.ext import commands
from utils.arabic_text import ArabicText

class Evaluation(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
    
    async def create_evaluation(self, member: discord.Member):
        """Create evaluation for new staff member"""
        settings = await self.bot.db.get_guild_settings(member.guild.id)
        if not settings or not settings.get('evaluation_channel'):
            return
        
        eval_channel = member.guild.get_channel(settings['evaluation_channel'])
        if not eval_channel:
            return
        
        # Check if channel supports sending messages
        if not isinstance(eval_channel, (discord.TextChannel, discord.Thread)):
            return
        
        # Create simple message instead of embed
        message_content = (
            f"📋 **Staff Evaluation**\n\n"
            f"👤 **Member:** {member.mention}\n\n"
            f"**Instructions:** React with ✅ to approve or ❌ to disapprove this staff member.\n\n"
            f"**Vote Counts:** ✅ 0 ❌ 0\n\n"
            f"*— SYSTEM*"
        )
        
        message = await eval_channel.send(message_content)
        
        # Add reaction emojis (only approve and disapprove)
        await message.add_reaction("✅")
        await message.add_reaction("❌")
        
        # Store evaluation in database
        await self.bot.db.create_evaluation(member.id, member.guild.id, message.id)
    
    @commands.Cog.listener()
    async def on_reaction_add(self, reaction, user):
        """Handle evaluation reactions"""
        if user.bot:
            return
        
        # Check if this is an evaluation message
        evaluation = await self.bot.db.get_evaluation_by_message(reaction.message.id)
        if not evaluation:
            return
        
        # Only accept specific emojis
        if str(reaction.emoji) not in ["✅", "❌"]:
            return
        
        # Check if user has staff permission
        settings = await self.bot.db.get_guild_settings(user.guild.id)
        if not settings:
            return
        
        staff_roles = await self.bot.db.get_staff_roles(user.guild.id)
        user_role_ids = {role.id for role in user.roles}
        
        if not any(role_id in staff_roles for role_id in user_role_ids):
            # Remove reaction if user doesn't have permission
            await reaction.remove(user)
            return
        
        # Check if user is trying to vote for themselves
        if user.id == evaluation['user_id']:
            await reaction.remove(user)
            return
        
        # Map emoji to vote type
        vote_mapping = {
            "✅": "positive",
            "❌": "negative"
        }
        
        vote_type = vote_mapping.get(str(reaction.emoji))
        if not vote_type:
            return
        
        # Record vote (will replace previous vote if exists)
        await self.bot.db.vote_evaluation(
            evaluation['id'],
            user.id,
            vote_type
        )
        
        # Remove user's other reactions to prevent multiple votes
        for emoji in ["✅", "❌"]:
            if emoji != str(reaction.emoji):
                try:
                    await reaction.message.remove_reaction(emoji, user)
                except:
                    pass
        
        # Update the message with current vote counts
        await self.update_evaluation_message(reaction.message, evaluation['id'])
        
        # Check if evaluation should be auto-approved
        await self.check_evaluation_completion(reaction.message, evaluation, user.guild)
    
    @commands.Cog.listener()
    async def on_reaction_remove(self, reaction, user):
        """Handle evaluation reaction removal"""
        if user.bot:
            return
        
        # Check if this is an evaluation message
        evaluation = await self.bot.db.get_evaluation_by_message(reaction.message.id)
        if not evaluation:
            return
        
        # Only handle specific emojis
        if str(reaction.emoji) not in ["✅", "❌"]:
            return
        
        # Remove vote from database
        await self.bot.db.remove_evaluation_vote(evaluation['id'], user.id)
        
        # Update the message
        await self.update_evaluation_message(reaction.message, evaluation['id'])
    
    async def update_evaluation_message(self, message, evaluation_id):
        """Update evaluation message with current vote counts"""
        try:
            votes = await self.bot.db.get_evaluation_votes(evaluation_id)
            
            positive_count = sum(1 for vote in votes if vote['vote_type'] == 'positive')
            negative_count = sum(1 for vote in votes if vote['vote_type'] == 'negative')
            
            # Get the member info from the original message
            lines = message.content.split('\n')
            member_line = None
            for line in lines:
                if line.startswith('👤 **Member:**'):
                    member_line = line
                    break
            
            if not member_line:
                return
            
            # Update message content with new vote counts
            updated_content = (
                f"📋 **Staff Evaluation**\n\n"
                f"{member_line}\n\n"
                f"**Instructions:** React with ✅ to approve or ❌ to disapprove this staff member.\n\n"
                f"**Vote Counts:** ✅ {positive_count} ❌ {negative_count}\n\n"
                f"*— SYSTEM*"
            )
            
            await message.edit(content=updated_content)
        except Exception as e:
            print(f"Error updating evaluation message: {e}")
    
    async def check_evaluation_completion(self, message, evaluation, guild):
        """Check if evaluation should be completed based on votes"""
        try:
            votes = await self.bot.db.get_evaluation_votes(evaluation['id'])
            positive_count = sum(1 for vote in votes if vote['vote_type'] == 'positive')
            negative_count = sum(1 for vote in votes if vote['vote_type'] == 'negative')
            
            # Define thresholds (can be configured later)
            approval_threshold = 3  # Need 3+ positive votes
            rejection_threshold = 2  # 2+ negative votes = rejection
            
            settings = await self.bot.db.get_guild_settings(guild.id)
            admin_role = guild.get_role(settings['admin_role']) if settings else None
            
            evaluated_member = guild.get_member(evaluation['user_id'])
            if not evaluated_member:
                return
            
            if positive_count >= approval_threshold:
                # Auto-approve
                approval_message = (
                    f"✅ **تم قبول العضو**\n\n"
                    f"تم قبول {evaluated_member.mention} في الطاقم بناءً على التصويت الإيجابي.\n\n"
                    f"**نتائج التصويت:**\n"
                    f"✅ موافق: {positive_count}\n"
                    f"❌ غير موافق: {negative_count}\n\n"
                    f"*— SYSTEM*"
                )
                
                # Mention admin role if available
                mention_text = ""
                if admin_role:
                    mention_text = f"{admin_role.mention} تم قبول عضو جديد في الطاقم."
                
                await message.edit(content=approval_message)
                await message.clear_reactions()
                
                if mention_text:
                    await message.channel.send(mention_text)
                    
            elif negative_count >= rejection_threshold:
                # Auto-reject
                rejection_message = (
                    f"❌ **تم رفض العضو**\n\n"
                    f"تم رفض {evaluated_member.mention} من الطاقم بناءً على التصويت السلبي.\n\n"
                    f"**نتائج التصويت:**\n"
                    f"✅ موافق: {positive_count}\n"
                    f"❌ غير موافق: {negative_count}\n\n"
                    f"*— SYSTEM*"
                )
                
                await message.edit(content=rejection_message)
                await message.clear_reactions()
                
        except Exception as e:
            print(f"Error checking evaluation completion: {e}")
    
    @commands.Cog.listener()
    async def on_member_update(self, before, after):
        """Handle role updates for automatic evaluation"""
        if before.roles == after.roles:
            return
        
        # Check if staff role was added or removed
        staff_roles = await self.bot.db.get_staff_roles(after.guild.id)
        if not staff_roles:
            return
        
        before_role_ids = {role.id for role in before.roles}
        after_role_ids = {role.id for role in after.roles}
        
        # Check if any staff role was added
        new_roles = after_role_ids - before_role_ids
        if any(role_id in staff_roles for role_id in new_roles):
            # Only create evaluation if this was a bot-approved addition
            pending_additions = getattr(self.bot, '_pending_bot_role_additions', set())
            if after.id in pending_additions:
                await self.create_evaluation(after)
                pending_additions.discard(after.id)  # Remove from pending list
        
        # Check if any staff role was removed
        removed_roles = before_role_ids - after_role_ids
        if any(role_id in staff_roles for role_id in removed_roles):
            await self.delete_evaluation_for_member(after)
    
    async def delete_evaluation_for_member(self, member):
        """Delete evaluation when staff role is removed"""
        try:
            settings = await self.bot.db.get_guild_settings(member.guild.id)
            if not settings or not settings.get('evaluation_channel'):
                return
            
            eval_channel = member.guild.get_channel(settings['evaluation_channel'])
            if not eval_channel:
                return
            
            # Find active evaluation for this member
            evaluation = await self.bot.db.get_active_evaluation(member.id, member.guild.id)
            if not evaluation:
                return
            
            try:
                # Get the message and delete it
                message = await eval_channel.fetch_message(evaluation['message_id'])
                await message.delete()
            except:
                pass
            
            # Remove evaluation from database
            await self.bot.db.delete_evaluation(evaluation['id'])
            
        except Exception as e:
            print(f"Error deleting evaluation: {e}")

async def setup(bot):
    await bot.add_cog(Evaluation(bot))
