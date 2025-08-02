class ArabicText:
    """Arabic text constants for the bot"""
    
    # Common messages
    NO_PERMISSION = "❌ لا تملك الصلاحية لاستخدام هذا الأمر!"
    SYSTEM_NOT_SETUP = "❌ لم يتم إعداد النظام بعد! استخدم `/setup_apply` لإعداده."
    BLACKLISTED = "⚫ أنت في القائمة السوداء ولا يمكنك التقديم للإدارة!"
    PENDING_APPLICATION = "⏳ لديك طلب معلق بالفعل! انتظر المراجعة قبل التقديم مرة أخرى."
    
    # Application messages
    APPLICATION_SENT = "✅ تم إرسال طلبك بنجاح! ستتلقى رد في الرسائل الخاصة."
    APPLICATION_ACCEPTED = "✅ تم قبول طلبك في الطاقم الإداري! مرحباً بك في الفريق."
    APPLICATION_REJECTED = "❌ تم رفض طلبك للأسف. يمكنك المحاولة مرة أخرى لاحقاً."
    APPLICATION_BLACKLISTED = "⚫ تم رفض طلبك وإضافتك للقائمة السوداء."
    
    # Points messages
    POINTS_AWARDED = "🎖️ تم منحك {points} نقطة لـ {action}!"
    INSUFFICIENT_POINTS = "❌ لا تملك نقاط كافية!"
    
    # Evaluation messages
    EVALUATION_CREATED = "📊 تم إنشاء تقييم للعضو الجديد!"
    VOTE_RECORDED = "✅ تم تسجيل تقييمك!"
    ALREADY_VOTED = "⚠️ لقد قمت بالتقييم مسبقاً! تم تحديث تقييمك."
    
    # Ticket messages
    TICKET_CLAIMED = "🎫 تم استلام التذكرة بنجاح!"
    TICKET_ALREADY_CLAIMED = "❌ التذكرة مستلمة بالفعل!"
    TICKET_CLOSED = "🔒 تم إغلاق التذكرة."
    OWN_TICKET_ERROR = "❌ لا يمكنك استلام تذكرتك الخاصة!"
    ACTIVE_TICKET_ERROR = "❌ لديك تذكرة نشطة بالفعل!"
    
    # Staff action messages  
    WARNING_ISSUED = "⚠️ تم إصدار تحذير بنجاح!"
    MUTE_ISSUED = "🔇 تم كتم العضو بنجاح!"
    BAN_ISSUED = "🔨 تم حظر العضو بنجاح!"
    
    # Error messages
    USER_NOT_FOUND = "❌ لم يتم العثور على العضو!"
    ROLE_NOT_FOUND = "❌ لم يتم العثور على الرتبة!"
    CHANNEL_NOT_FOUND = "❌ لم يتم العثور على القناة!"
    DATABASE_ERROR = "❌ حدث خطأ في قاعدة البيانات!"
    UNKNOWN_ERROR = "❌ حدث خطأ غير متوقع!"
    
    # Success messages
    SETUP_COMPLETE = "✅ تم إعداد النظام بنجاح!"
    SETTINGS_UPDATED = "✅ تم تحديث الإعدادات بنجاح!"
    BLACKLIST_ADDED = "⚫ تم إضافة العضو للقائمة السوداء!"
    BLACKLIST_REMOVED = "✅ تم إزالة العضو من القائمة السوداء!"
    
    # Help messages
    HELP_SETUP = """
    **إعداد نظام التقديم:**
    `/setup_apply` - إعداد قنوات ورتب النظام
    `/set_questions` - تحديد أسئلة التقديم
    `/blacklist` - إدارة القائمة السوداء
    """
    
    HELP_STAFF = """
    **أوامر الطاقم:**
    `/warning` - إعطاء تحذير
    `/mute` - كتم عضو
    `/ban` - حظر عضو
    `/points` - عرض النقاط
    `/leaderboard` - ترتيب النقاط
    """
    
    HELP_TICKETS = """
    **نظام التذاكر:**
    - استلام التذاكر للحصول على نقاط
    - إغلاق التذاكر عند الانتهاء
    - عدم السماح بأكثر من تذكرة واحدة للعضو
    """
    
    @staticmethod
    def format_points_message(points: int, action: str) -> str:
        """Format points award message"""
        return ArabicText.POINTS_AWARDED.format(points=points, action=action)
    
    @staticmethod
    def get_action_name(action: str) -> str:
        """Get Arabic name for action"""
        action_names = {
            'WARNING': 'التحذير',
            'MUTE': 'الكتم', 
            'BAN': 'الحظر',
            'TICKET_CLAIM': 'استلام التذكرة'
        }
        return action_names.get(action.upper(), action)
