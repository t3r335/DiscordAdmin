# Staff Management Discord Bot

## Overview

This is a Discord staff management bot built in Python using discord.py. The bot provides a comprehensive system for managing Discord server staff members, including application processing, staff evaluation, points tracking, and ticket management. It features multilingual support with Arabic text constants and uses SQLite for data persistence.

## User Preferences

Preferred communication style: Simple, everyday language.

## Recent Changes (August 1, 2025)

### Administrator Privileges System & Application Restrictions (Latest Update)
- **Auto-Approval for Administrator-Added Roles**: When someone with Administrator permissions adds a staff role to a member, they bypass the evaluation system entirely
- **Audit Log Integration**: System checks Discord audit logs to identify who added the role and their permissions
- **New Command `/promote_admin`**: Allows administrators to directly promote members to staff roles without evaluation
- **Enhanced Welcome Messages**: Different welcome messages for auto-approved vs. evaluation-required members
- **Admin Notifications**: Evaluation channel receives notifications about administrator-approved members
- **Missing Commands Restored**: Added `/apply` and `/setup` commands that were previously missing
- **Question Skip Removal**: Removed the ability to skip questions during application interviews - all questions must now be answered
- **Stricter Application Process**: Enhanced user instructions to emphasize that all questions are mandatory

### Enhanced Application System
- **Private Message Confirmation**: Application process now sends confirmation buttons to user's DMs first, with fallback to ephemeral messages
- **Comprehensive DM Notifications**: Detailed private messages for accepted, rejected, and blacklisted users with specific instructions and guidance
- **Automatic Welcome Messages**: New staff members receive welcome DMs explaining the evaluation process
- **Application Message Cleanup**: Original application messages are automatically deleted after successful submission
- **12-Hour Cooldown System**: Users can now reapply every 12 hours instead of only once, with precise remaining time display
- **Application Deletion & Cooldown Reset**: Admins can delete applications via command or button, allowing immediate reapplication
- **Administrator Testing Mode**: Administrators bypass cooldown and pending application restrictions for unlimited testing applications
- **Interactive Interview System**: Revolutionary chat-based interview system where the bot asks questions one by one like a real conversation instead of static forms

### Modern Staff Evaluation System
- **Simple Message Format**: Converted from embeds to plain messages for cleaner display
- **SYSTEM Branding**: Professional evaluation interface with SYSTEM author identification
- **Simplified Voting**: Only approve (✅) and disapprove (❌) reactions for streamlined decisions
- **Auto-Completion**: Automatic approval with 3+ positive votes, rejection with 2+ negative votes
- **Smart Notifications**: Private messages sent only for automatic evaluation approval/rejection, not manual role assignment
- **Admin Notifications**: Automatic admin role mentions when new staff members are approved
- **Auto-Cleanup**: Evaluation messages automatically deleted when staff roles are removed
- **Bot-Only Evaluations**: Evaluations only trigger for bot-approved applications, not manual role assignments
- **Real-time Updates**: Vote counts displayed and updated immediately in message

### Enhanced Ticket Management System (Latest Update)
- **Professional Embed Design**: New `/ticket_embed` command creates ticket panels exactly matching Discord embed designs
- **Simple One-Click Tickets**: New `/simple_ticket_panel` command creates instant ticket creation with just one button press
- **Multiple Panel Types**: Four different ticket creation methods to suit different needs
  - **Professional Embed Panel**: Exact replica of provided Discord embed design with red "افتح تكت" button
  - **Simple Panel**: One-click ticket creation - click button and get instant private thread
  - **Interview Panel**: Interactive questionnaire in DMs before creating ticket  
  - **Form Panel**: Detailed modal forms with priority and description fields
- **Instant Thread Creation**: Simple tickets create private threads immediately without complex forms
- **Professional Interface**: Clean Arabic interface with clear instructions and appealing design
- **Priority System**: Three priority levels (High 🔴, Medium 🟡, Low 🟢) with expected response times
- **Statistics Dashboard**: `/ticket_stats` showing active/closed tickets and top staff performance
- **Single Ticket Enforcement**: Users can only have one active ticket at a time - duplicates automatically closed
- **Enhanced Ticket Claiming**: Staff cannot claim tickets if they already have an active ticket
- **Automatic Thread Management**: Smart thread creation in designated categories with proper naming
- **Database Integration**: Full ticket tracking with statistics and staff performance metrics

### Bug Fixes & Stability
- **Database Method Fix**: Resolved AttributeError for missing get_pending_application method by updating to use has_pending_application
- **Discord Token Integration**: Successfully configured DISCORD_TOKEN environment variable for bot authentication
- **Type Safety Improvements**: Fixed LSP errors by adding proper type checking for Discord channel types and UI components
- **Bot Authentication Fixed**: Resolved startup failure by requesting and configuring Discord bot token
- **All Systems Operational**: Bot now fully functional with all features working correctly - connected to Discord Gateway with all cogs loaded

### Enhanced Notification System
- **Detailed Status Messages**: More informative success/error messages throughout the system
- **Contextual Help**: Better guidance for users at each step of the application process
- **Arabic Language Optimization**: All messages optimized for Arabic-speaking communities

## System Architecture

### Bot Framework
- **Discord.py**: Core Discord API wrapper for bot functionality
- **Commands Extension**: Utilizes both slash commands (app_commands) and traditional prefix commands
- **Cogs System**: Modular architecture with separate cogs for different functionalities (application, evaluation, points, tickets)

### Database Layer
- **SQLite with aiosqlite**: Asynchronous SQLite operations for data persistence
- **Schema Design**: Four main tables - guild_settings, applications, blacklist, and implied tables for evaluations, points, and tickets
- **Database Class**: Centralized database operations with connection management

### Configuration Management
- **Environment Variables**: Uses python-dotenv for configuration management
- **Config Class**: Centralized configuration with validation and default values
- **Points System**: Configurable point values for different staff actions (warnings, mutes, bans, ticket claims)

### User Interface Components
- **Discord Views**: Interactive UI components using discord.py's View system
- **Modal Forms**: Application forms with dynamic question handling
- **Button Interactions**: Staff evaluation voting, ticket claiming, and application processing

### Application System
- **Interactive Interview Process**: Revolutionary chat-based system where users answer questions in real-time conversation
- **Multi-step Process**: Application submission, review, and approval workflow
- **Dynamic Questions**: Configurable application questions stored in database
- **Smart Interview Controls**: Users can skip questions, cancel, or finish early with commands
- **10-Minute Interview Sessions**: Timed interviews with automatic timeout protection
- **Real-time Feedback**: Immediate confirmation of answers and progress tracking
- **Blacklist Management**: Automatic blacklisting for rejected applications
- **Role Assignment**: Automatic staff role assignment upon approval

### Staff Evaluation System
- **Automatic Triggers**: Evaluations created when staff roles are assigned
- **Voting Mechanism**: Positive/negative voting system for new staff members
- **Permission Checks**: Only existing staff can participate in evaluations

### Points and Moderation
- **Action Tracking**: Points awarded for moderation actions (warnings, mutes, bans)
- **Staff Performance**: Points system to track staff activity and performance
- **Evidence Support**: Optional evidence links for moderation actions

### Ticket Management
- **Thread Integration**: Automatic ticket detection based on thread naming convention
- **Claim System**: Staff members can claim tickets for points
- **Activity Tracking**: Database tracking of active and closed tickets

### Internationalization
- **Arabic Support**: Comprehensive Arabic text constants for Middle Eastern communities
- **Text Management**: Centralized text constants in ArabicText utility class
- **User-friendly Messages**: Clear feedback messages for all user interactions

### Security and Permissions
- **Role-based Access**: Different permission levels for staff and admin roles
- **Self-action Prevention**: Users cannot perform actions on themselves
- **Guild Isolation**: All data is guild-specific with proper isolation

### Error Handling and Logging
- **Comprehensive Logging**: File and console logging with configurable levels
- **Graceful Degradation**: Proper error handling with user-friendly messages
- **Input Validation**: Robust validation for user inputs and database operations

## External Dependencies

### Discord Integration
- **Discord API**: Primary platform integration through discord.py library
- **Bot Permissions**: Requires specific Discord permissions for message content, members, and guilds
- **Webhook Support**: Implied webhook functionality for notifications

### Database
- **SQLite**: Local database storage with aiosqlite for async operations
- **No External DB**: Self-contained database solution requiring no external database servers

### Environment Configuration
- **python-dotenv**: Environment variable management from .env files
- **OS Environment**: Fallback to system environment variables

### Python Libraries
- **asyncio**: Asynchronous operation support throughout the application
- **json**: Data serialization for complex database fields
- **logging**: Built-in Python logging for monitoring and debugging
- **typing**: Type hints for better code maintainability

### Development Tools
- **No External APIs**: Self-contained system with no external API dependencies
- **File-based Logging**: Local log file generation for monitoring
- **Configuration Validation**: Built-in validation for required environment variables