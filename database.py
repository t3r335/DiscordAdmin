import aiosqlite
import json
import logging
import datetime
from typing import List, Dict, Optional, Tuple
from config import Config

class Database:
    def __init__(self, db_path: str = None):
        self.db_path = db_path or Config.DATABASE_URL
    
    async def setup(self):
        """Initialize database tables"""
        async with aiosqlite.connect(self.db_path) as db:
            # Guild settings
            await db.execute('''
                CREATE TABLE IF NOT EXISTS guild_settings (
                    guild_id INTEGER PRIMARY KEY,
                    application_channel INTEGER,
                    evaluation_channel INTEGER,
                    staff_role INTEGER,
                    admin_role INTEGER,
                    questions TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Applications
            await db.execute('''
                CREATE TABLE IF NOT EXISTS applications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    guild_id INTEGER NOT NULL,
                    status TEXT DEFAULT 'pending',
                    answers TEXT,
                    reviewed_by INTEGER,
                    review_reason TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    reviewed_at TIMESTAMP
                )
            ''')
            
            # Blacklist
            await db.execute('''
                CREATE TABLE IF NOT EXISTS blacklist (
                    user_id INTEGER,
                    guild_id INTEGER,
                    reason TEXT,
                    blacklisted_by INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (user_id, guild_id)
                )
            ''')
            
            # Evaluations
            await db.execute('''
                CREATE TABLE IF NOT EXISTS evaluations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    guild_id INTEGER NOT NULL,
                    message_id INTEGER,
                    positive_votes INTEGER DEFAULT 0,
                    negative_votes INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Evaluation votes
            await db.execute('''
                CREATE TABLE IF NOT EXISTS evaluation_votes (
                    evaluation_id INTEGER,
                    voter_id INTEGER,
                    vote_type TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (evaluation_id, voter_id),
                    FOREIGN KEY (evaluation_id) REFERENCES evaluations (id)
                )
            ''')
            
            # Staff points
            await db.execute('''
                CREATE TABLE IF NOT EXISTS staff_points (
                    user_id INTEGER,
                    guild_id INTEGER,
                    points INTEGER DEFAULT 0,
                    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (user_id, guild_id)
                )
            ''')
            
            # Point logs
            await db.execute('''
                CREATE TABLE IF NOT EXISTS point_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    guild_id INTEGER NOT NULL,
                    action TEXT NOT NULL,
                    points INTEGER NOT NULL,
                    target_user INTEGER,
                    reason TEXT,
                    evidence TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Active tickets
            await db.execute('''
                CREATE TABLE IF NOT EXISTS active_tickets (
                    user_id INTEGER,
                    guild_id INTEGER,
                    channel_id INTEGER,
                    claimed_by INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (user_id, guild_id)
                )
            ''')
            
            await db.commit()
            logging.info('تم إعداد قاعدة البيانات بنجاح')
    
    # Guild Settings Methods
    async def set_guild_settings(self, guild_id: int, **kwargs):
        """Update guild settings"""
        async with aiosqlite.connect(self.db_path) as db:
            # Get current settings
            cursor = await db.execute(
                'SELECT * FROM guild_settings WHERE guild_id = ?',
                (guild_id,)
            )
            current = await cursor.fetchone()
            
            if current:
                # Update existing
                set_clause = ', '.join([f'{key} = ?' for key in kwargs.keys()])
                query = f'UPDATE guild_settings SET {set_clause} WHERE guild_id = ?'
                values = list(kwargs.values()) + [guild_id]
            else:
                # Insert new
                columns = ['guild_id'] + list(kwargs.keys())
                placeholders = '?, ' + ', '.join(['?'] * len(kwargs))
                query = f'INSERT INTO guild_settings ({", ".join(columns)}) VALUES ({placeholders})'
                values = [guild_id] + list(kwargs.values())
            
            await db.execute(query, values)
            await db.commit()
    
    async def get_guild_settings(self, guild_id: int) -> Optional[Dict]:
        """Get guild settings"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                'SELECT * FROM guild_settings WHERE guild_id = ?',
                (guild_id,)
            )
            row = await cursor.fetchone()
            return dict(row) if row else None
    
    async def get_staff_roles(self, guild_id: int) -> List[int]:
        """Get staff roles for a guild"""
        settings = await self.get_guild_settings(guild_id)
        if not settings:
            return []
        
        roles = []
        if settings.get('staff_role'):
            roles.append(settings['staff_role'])
        if settings.get('admin_role'):
            roles.append(settings['admin_role'])
        
        return roles
    
    # Application Methods
    async def create_application(self, user_id: int, guild_id: int, answers: Dict) -> int:
        """Create new application"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                'INSERT INTO applications (user_id, guild_id, answers) VALUES (?, ?, ?)',
                (user_id, guild_id, json.dumps(answers))
            )
            await db.commit()
            return cursor.lastrowid
    
    async def update_application_status(self, app_id: int, status: str, reviewed_by: int, reason: str = None):
        """Update application status"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                'UPDATE applications SET status = ?, reviewed_by = ?, review_reason = ?, reviewed_at = CURRENT_TIMESTAMP WHERE id = ?',
                (status, reviewed_by, reason, app_id)
            )
            await db.commit()
    
    async def get_application(self, app_id: int) -> Optional[Dict]:
        """Get application by ID"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                'SELECT * FROM applications WHERE id = ?',
                (app_id,)
            )
            row = await cursor.fetchone()
            if row:
                result = dict(row)
                result['answers'] = json.loads(result['answers']) if result['answers'] else {}
                return result
            return None
    
    async def has_pending_application(self, user_id: int, guild_id: int) -> bool:
        """Check if user has pending application"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                'SELECT 1 FROM applications WHERE user_id = ? AND guild_id = ? AND status = "pending"',
                (user_id, guild_id)
            )
            return await cursor.fetchone() is not None
    
    async def can_apply_again(self, user_id: int, guild_id: int) -> Tuple[bool, Optional[int]]:
        """Check if user can apply again (12 hour cooldown) - ignores deleted applications"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                'SELECT created_at FROM applications WHERE user_id = ? AND guild_id = ? AND status != "deleted" ORDER BY created_at DESC LIMIT 1',
                (user_id, guild_id)
            )
            result = await cursor.fetchone()
            
            if not result:
                return True, None  # No previous application or all deleted
            
            # Parse the timestamp
            last_app_time = datetime.datetime.fromisoformat(result[0])
            current_time = datetime.datetime.now()
            time_diff = current_time - last_app_time
            
            # 12 hours cooldown
            cooldown_hours = 12
            if time_diff.total_seconds() < cooldown_hours * 3600:
                remaining_seconds = int(cooldown_hours * 3600 - time_diff.total_seconds())
                return False, remaining_seconds
            
            return True, None
    
    async def delete_application(self, app_id: int, deleted_by: int):
        """Mark application as deleted"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                'UPDATE applications SET status = ?, reviewed_by = ?, reviewed_at = CURRENT_TIMESTAMP WHERE id = ?',
                ("deleted", deleted_by, app_id)
            )
            await db.commit()
    
    # Blacklist Methods
    async def add_to_blacklist(self, user_id: int, guild_id: int, reason: str, blacklisted_by: int):
        """Add user to blacklist"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                'INSERT OR REPLACE INTO blacklist (user_id, guild_id, reason, blacklisted_by) VALUES (?, ?, ?, ?)',
                (user_id, guild_id, reason, blacklisted_by)
            )
            await db.commit()
    
    async def remove_from_blacklist(self, user_id: int, guild_id: int):
        """Remove user from blacklist"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                'DELETE FROM blacklist WHERE user_id = ? AND guild_id = ?',
                (user_id, guild_id)
            )
            await db.commit()
    
    async def is_blacklisted(self, user_id: int, guild_id: int) -> bool:
        """Check if user is blacklisted"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                'SELECT 1 FROM blacklist WHERE user_id = ? AND guild_id = ?',
                (user_id, guild_id)
            )
            return await cursor.fetchone() is not None
    
    # Evaluation Methods
    async def create_evaluation(self, user_id: int, guild_id: int, message_id: int) -> int:
        """Create new evaluation"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                'INSERT INTO evaluations (user_id, guild_id, message_id) VALUES (?, ?, ?)',
                (user_id, guild_id, message_id)
            )
            await db.commit()
            return cursor.lastrowid
    
    async def vote_evaluation(self, evaluation_id: int, voter_id: int, vote_type: str) -> bool:
        """Vote on evaluation (returns True if vote was recorded)"""
        async with aiosqlite.connect(self.db_path) as db:
            # Remove previous vote if exists
            await db.execute(
                'DELETE FROM evaluation_votes WHERE evaluation_id = ? AND voter_id = ?',
                (evaluation_id, voter_id)
            )
            
            # Add new vote
            await db.execute(
                'INSERT INTO evaluation_votes (evaluation_id, voter_id, vote_type) VALUES (?, ?, ?)',
                (evaluation_id, voter_id, vote_type)
            )
            
            # Update evaluation counts
            cursor = await db.execute(
                'SELECT SUM(CASE WHEN vote_type = "positive" THEN 1 ELSE 0 END) as positive, SUM(CASE WHEN vote_type = "negative" THEN 1 ELSE 0 END) as negative FROM evaluation_votes WHERE evaluation_id = ?',
                (evaluation_id,)
            )
            
            counts = await cursor.fetchone()
            positive, negative = counts[0] or 0, counts[1] or 0
            
            await db.execute(
                'UPDATE evaluations SET positive_votes = ?, negative_votes = ? WHERE id = ?',
                (positive, negative, evaluation_id)
            )
            
            await db.commit()
            return True
    
    async def get_evaluation_by_message(self, message_id: int) -> Optional[Dict]:
        """Get evaluation by message ID"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                'SELECT * FROM evaluations WHERE message_id = ?',
                (message_id,)
            )
            row = await cursor.fetchone()
            return dict(row) if row else None
    
    async def remove_evaluation_vote(self, evaluation_id: int, voter_id: int):
        """Remove evaluation vote"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                'DELETE FROM evaluation_votes WHERE evaluation_id = ? AND voter_id = ?',
                (evaluation_id, voter_id)
            )
            
            # Update evaluation counts
            cursor = await db.execute(
                'SELECT SUM(CASE WHEN vote_type = "positive" THEN 1 ELSE 0 END) as positive, SUM(CASE WHEN vote_type = "negative" THEN 1 ELSE 0 END) as negative FROM evaluation_votes WHERE evaluation_id = ?',
                (evaluation_id,)
            )
            
            counts = await cursor.fetchone()
            positive, negative = counts[0] or 0, counts[1] or 0
            
            await db.execute(
                'UPDATE evaluations SET positive_votes = ?, negative_votes = ? WHERE id = ?',
                (positive, negative, evaluation_id)
            )
            
            await db.commit()
    
    async def get_evaluation_votes(self, evaluation_id: int) -> List[Dict]:
        """Get all votes for an evaluation"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                'SELECT * FROM evaluation_votes WHERE evaluation_id = ?',
                (evaluation_id,)
            )
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]
    
    async def get_active_evaluation(self, user_id: int, guild_id: int) -> Optional[Dict]:
        """Get active evaluation for a user"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                'SELECT * FROM evaluations WHERE user_id = ? AND guild_id = ? AND status = "active"',
                (user_id, guild_id)
            )
            row = await cursor.fetchone()
            return dict(row) if row else None
    
    async def delete_evaluation(self, evaluation_id: int):
        """Delete evaluation and its votes"""
        async with aiosqlite.connect(self.db_path) as db:
            # Delete votes first
            await db.execute(
                'DELETE FROM evaluation_votes WHERE evaluation_id = ?',
                (evaluation_id,)
            )
            # Delete evaluation
            await db.execute(
                'DELETE FROM evaluations WHERE id = ?',
                (evaluation_id,)
            )
            await db.commit()
    
    # Points Methods
    async def add_points(self, user_id: int, guild_id: int, points: int, action: str, target_user: int = None, reason: str = None, evidence: str = None):
        """Add points to user"""
        async with aiosqlite.connect(self.db_path) as db:
            # Update total points
            await db.execute(
                'INSERT INTO staff_points (user_id, guild_id, points) VALUES (?, ?, ?) ON CONFLICT(user_id, guild_id) DO UPDATE SET points = points + ?, last_updated = CURRENT_TIMESTAMP',
                (user_id, guild_id, points, points)
            )
            
            # Log the action
            await db.execute(
                'INSERT INTO point_logs (user_id, guild_id, action, points, target_user, reason, evidence) VALUES (?, ?, ?, ?, ?, ?, ?)',
                (user_id, guild_id, action, points, target_user, reason, evidence)
            )
            
            await db.commit()
    
    async def get_user_points(self, user_id: int, guild_id: int) -> int:
        """Get user points"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                'SELECT points FROM staff_points WHERE user_id = ? AND guild_id = ?',
                (user_id, guild_id)
            )
            result = await cursor.fetchone()
            return result[0] if result else 0
    
    async def get_leaderboard(self, guild_id: int, limit: int = 10) -> List[Tuple[int, int]]:
        """Get points leaderboard"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                'SELECT user_id, points FROM staff_points WHERE guild_id = ? ORDER BY points DESC LIMIT ?',
                (guild_id, limit)
            )
            return await cursor.fetchall()
    
    # Ticket Methods
    async def create_ticket(self, user_id: int, guild_id: int, channel_id: int):
        """Create active ticket"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                'INSERT OR REPLACE INTO active_tickets (user_id, guild_id, channel_id) VALUES (?, ?, ?)',
                (user_id, guild_id, channel_id)
            )
            await db.commit()
    
    async def claim_ticket(self, user_id: int, guild_id: int, claimed_by: int) -> bool:
        """Claim ticket (returns True if successful)"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                'SELECT claimed_by FROM active_tickets WHERE user_id = ? AND guild_id = ?',
                (user_id, guild_id)
            )
            ticket = await cursor.fetchone()
            
            if not ticket:
                return False
            
            if ticket[0] is not None:  # Already claimed
                return False
            
            await db.execute(
                'UPDATE active_tickets SET claimed_by = ? WHERE user_id = ? AND guild_id = ?',
                (claimed_by, user_id, guild_id)
            )
            await db.commit()
            return True
    
    async def close_ticket(self, user_id: int, guild_id: int):
        """Close/remove ticket"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                'DELETE FROM active_tickets WHERE user_id = ? AND guild_id = ?',
                (user_id, guild_id)
            )
            await db.commit()
    
    async def has_active_ticket(self, user_id: int, guild_id: int) -> bool:
        """Check if user has active ticket"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                'SELECT 1 FROM active_tickets WHERE user_id = ? AND guild_id = ?',
                (user_id, guild_id)
            )
            return await cursor.fetchone() is not None
    
    async def get_ticket_info(self, user_id: int, guild_id: int) -> Optional[Dict]:
        """Get ticket information"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                'SELECT * FROM active_tickets WHERE user_id = ? AND guild_id = ?',
                (user_id, guild_id)
            )
            row = await cursor.fetchone()
            return dict(row) if row else None
    
    async def update_guild_setting(self, guild_id: int, setting_name: str, value):
        """Update a specific guild setting"""
        async with aiosqlite.connect(self.db_path) as db:
            # Check if guild exists
            cursor = await db.execute(
                'SELECT 1 FROM guild_settings WHERE guild_id = ?',
                (guild_id,)
            )
            exists = await cursor.fetchone()
            
            if exists:
                # Update existing setting
                if setting_name == 'ticket_category':
                    # Add ticket_category column if it doesn't exist
                    try:
                        await db.execute('ALTER TABLE guild_settings ADD COLUMN ticket_category INTEGER')
                    except:
                        pass  # Column already exists
                    
                    await db.execute(
                        'UPDATE guild_settings SET ticket_category = ? WHERE guild_id = ?',
                        (value, guild_id)
                    )
                else:
                    # Handle other settings
                    await db.execute(
                        f'UPDATE guild_settings SET {setting_name} = ? WHERE guild_id = ?',
                        (value, guild_id)
                    )
            else:
                # Create new guild settings
                if setting_name == 'ticket_category':
                    await db.execute(
                        'INSERT INTO guild_settings (guild_id, ticket_category) VALUES (?, ?)',
                        (guild_id, value)
                    )
                else:
                    await db.execute(
                        f'INSERT INTO guild_settings (guild_id, {setting_name}) VALUES (?, ?)',
                        (guild_id, value)
                    )
            
            await db.commit()
    
    async def get_ticket_stats(self, guild_id: int) -> Dict:
        """Get ticket statistics for guild"""
        async with aiosqlite.connect(self.db_path) as db:
            stats = {}
            
            # Active tickets count
            cursor = await db.execute(
                'SELECT COUNT(*) FROM active_tickets WHERE guild_id = ?',
                (guild_id,)
            )
            stats['active_tickets'] = (await cursor.fetchone())[0]
            
            # Closed tickets count (using point logs)
            cursor = await db.execute(
                'SELECT COUNT(*) FROM point_logs WHERE guild_id = ? AND action = ?',
                (guild_id, 'TICKET_CLAIM')
            )
            stats['closed_tickets'] = (await cursor.fetchone())[0]
            
            # Total tickets
            stats['total_tickets'] = stats['active_tickets'] + stats['closed_tickets']
            
            # Top staff by tickets handled
            cursor = await db.execute('''
                SELECT user_id, COUNT(*) as count 
                FROM point_logs 
                WHERE guild_id = ? AND action = ? 
                GROUP BY user_id 
                ORDER BY count DESC 
                LIMIT 10
            ''', (guild_id, 'TICKET_CLAIM'))
            
            stats['top_staff'] = await cursor.fetchall()
            
            return stats
