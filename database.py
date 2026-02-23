import sqlite3
import json
from datetime import datetime, timedelta

DATABASE = 'bot_data.db'

def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()

    # جدول إعدادات الأوامر
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS command_settings (
            guild_id TEXT NOT NULL,
            command_name TEXT NOT NULL,
            allowed_roles TEXT,
            aliases TEXT,
            is_enabled INTEGER DEFAULT 1,
            PRIMARY KEY (guild_id, command_name)
        )
    ''')

    # جدول السيرفرات
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS servers (
            guild_id TEXT PRIMARY KEY,
            guild_name TEXT,
            owner_id TEXT,
            joined_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # جدول الأعضاء
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS members (
            user_id TEXT NOT NULL,
            guild_id TEXT NOT NULL,
            username TEXT,
            status TEXT,
            last_seen DATETIME DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (user_id, guild_id)
        )
    ''')

    # جدول التحذيرات
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS warnings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            guild_id TEXT NOT NULL,
            moderator_id TEXT NOT NULL,
            reason TEXT,
            warned_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # جدول المحظورين
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS banned_users (
            user_id TEXT NOT NULL,
            guild_id TEXT NOT NULL,
            username TEXT,
            moderator_id TEXT,
            reason TEXT,
            banned_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (user_id, guild_id)
        )
    ''')

    # جدول التذاكر
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id TEXT NOT NULL,
            channel_id TEXT UNIQUE,
            user_id TEXT NOT NULL,
            user_name TEXT,
            category TEXT,
            status TEXT DEFAULT 'open',
            claimed_by TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            closed_at DATETIME,
            closed_by TEXT
        )
    ''')

    # ========== جدول إعدادات التذاكر (معدل مع admin_roles) ==========
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS ticket_settings (
            guild_id TEXT PRIMARY KEY,
            category_id TEXT,
            log_channel_id TEXT,
            support_roles TEXT,
            admin_roles TEXT,
            welcome_title TEXT,
            welcome_description TEXT,
            welcome_color TEXT,
            claim_button_color TEXT,
            claim_button_emoji TEXT,
            manage_button_color TEXT,
            manage_button_emoji TEXT
        )
    ''')

    # جدول بانلات التذاكر
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS ticket_panels (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id TEXT NOT NULL,
            panel_number INTEGER NOT NULL,
            panel_name TEXT,
            channel_id TEXT,
            message_id TEXT,
            message_type TEXT,
            content TEXT,
            embed_title TEXT,
            embed_description TEXT,
            embed_color TEXT,
            image_url TEXT,
            thumbnail_url TEXT,
            interaction_type TEXT,
            menu_placeholder TEXT,
            options TEXT,
            UNIQUE(guild_id, panel_number)
        )
    ''')

    # جدول سجل الأوامر
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS command_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id TEXT NOT NULL,
            user_id TEXT NOT NULL,
            command TEXT NOT NULL,
            target TEXT,
            reason TEXT,
            used_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    conn.commit()
    conn.close()
    print("✅ تم تهيئة قاعدة البيانات")

init_db()

# ========== دوال إعدادات الأوامر ==========
def get_command_settings(guild_id, command_name):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT allowed_roles, aliases, is_enabled FROM command_settings
        WHERE guild_id = ? AND command_name = ?
    ''', (str(guild_id), command_name))
    row = cursor.fetchone()
    conn.close()
    if row:
        allowed_roles = row['allowed_roles'].split(',') if row['allowed_roles'] else []
        aliases = row['aliases'].split(',') if row['aliases'] else []
        return {
            'allowed_roles': allowed_roles,
            'aliases': aliases,
            'is_enabled': row['is_enabled']
        }
    return {'allowed_roles': [], 'aliases': [], 'is_enabled': 1}

def save_command_settings(guild_id, command_name, allowed_roles=None, aliases=None, is_enabled=1):
    conn = get_db_connection()
    cursor = conn.cursor()
    allowed_roles_str = ','.join(allowed_roles) if allowed_roles else ''
    aliases_str = ','.join(aliases) if aliases else ''
    cursor.execute('''
        INSERT OR REPLACE INTO command_settings (guild_id, command_name, allowed_roles, aliases, is_enabled)
        VALUES (?, ?, ?, ?, ?)
    ''', (str(guild_id), command_name, allowed_roles_str, aliases_str, is_enabled))
    conn.commit()
    conn.close()
    return True

def get_all_command_settings(guild_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT command_name, allowed_roles, aliases, is_enabled FROM command_settings WHERE guild_id = ?', (str(guild_id),))
    rows = cursor.fetchall()
    conn.close()
    settings = {}
    for row in rows:
        settings[row['command_name']] = {
            'allowed_roles': row['allowed_roles'].split(',') if row['allowed_roles'] else [],
            'aliases': row['aliases'].split(',') if row['aliases'] else [],
            'is_enabled': row['is_enabled']
        }
    return settings

# ========== دوال السيرفرات والأعضاء ==========
def add_server(guild_id, guild_name, owner_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT OR REPLACE INTO servers (guild_id, guild_name, owner_id)
        VALUES (?, ?, ?)
    ''', (str(guild_id), guild_name, str(owner_id)))
    conn.commit()
    conn.close()

def add_member(user_id, guild_id, username, status):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT OR REPLACE INTO members (user_id, guild_id, username, status, last_seen)
        VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
    ''', (str(user_id), str(guild_id), username, status))
    conn.commit()
    conn.close()

def get_server_members(guild_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT user_id, username, status FROM members WHERE guild_id = ? ORDER BY last_seen DESC', (str(guild_id),))
    rows = cursor.fetchall()
    conn.close()
    return [(row['user_id'], row['username'], row['status']) for row in rows]

def get_all_servers():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM servers ORDER BY joined_at DESC')
    rows = cursor.fetchall()
    conn.close()
    return rows

# ========== دوال التحذيرات والمحظورين ==========
def add_warning(user_id, guild_id, reason, moderator_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO warnings (user_id, guild_id, reason, moderator_id)
        VALUES (?, ?, ?, ?)
    ''', (str(user_id), str(guild_id), reason, str(moderator_id)))
    conn.commit()
    conn.close()

def get_user_warnings(user_id, guild_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT reason, warned_at, moderator_id FROM warnings
        WHERE user_id = ? AND guild_id = ? ORDER BY warned_at DESC
    ''', (str(user_id), str(guild_id)))
    rows = cursor.fetchall()
    conn.close()
    return [{'reason': row['reason'], 'warned_at': row['warned_at'], 'moderator_id': row['moderator_id']} for row in rows]

def ban_user(guild_id, user_id, username, reason, moderator_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT OR REPLACE INTO banned_users (guild_id, user_id, username, reason, moderator_id)
        VALUES (?, ?, ?, ?, ?)
    ''', (str(guild_id), str(user_id), username, reason, str(moderator_id)))
    conn.commit()
    conn.close()

def unban_user(guild_id, user_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM banned_users WHERE guild_id = ? AND user_id = ?', (str(guild_id), str(user_id)))
    conn.commit()
    conn.close()

def get_banned_users(guild_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT user_id, username, reason, banned_at FROM banned_users WHERE guild_id = ? ORDER BY banned_at DESC', (str(guild_id),))
    rows = cursor.fetchall()
    conn.close()
    return [{'user_id': row['user_id'], 'username': row['username'], 'reason': row['reason'], 'banned_at': row['banned_at']} for row in rows]

# ========== دوال التذاكر ==========
def get_server_ticket_settings(guild_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM ticket_settings WHERE guild_id = ?', (str(guild_id),))
    row = cursor.fetchone()
    conn.close()
    if row:
        settings = dict(row)
        # تحويل النصوص المفصولة بفواصل إلى قوائم
        if settings.get('support_roles'):
            settings['support_roles'] = settings['support_roles'].split(',') if settings['support_roles'] else []
        if settings.get('admin_roles'):
            settings['admin_roles'] = settings['admin_roles'].split(',') if settings['admin_roles'] else []
        return settings
    return {}

def save_ticket_settings(guild_id, data):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # تحويل القوائم إلى نصوص مفصولة بفواصل للتخزين
    support_roles = ','.join(data.get('support_roles', [])) if data.get('support_roles') else ''
    admin_roles = ','.join(data.get('admin_roles', [])) if data.get('admin_roles') else ''
    
    cursor.execute('''
        INSERT OR REPLACE INTO ticket_settings (
            guild_id, category_id, log_channel_id, support_roles, admin_roles,
            welcome_title, welcome_description, welcome_color,
            claim_button_color, claim_button_emoji,
            manage_button_color, manage_button_emoji
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        str(guild_id),
        data.get('category_id'),
        data.get('log_channel_id'),
        support_roles,
        admin_roles,
        data.get('welcome_title'),
        data.get('welcome_description'),
        data.get('welcome_color'),
        data.get('claim_button_color'),
        data.get('claim_button_emoji'),
        data.get('manage_button_color'),
        data.get('manage_button_emoji')
    ))
    conn.commit()
    conn.close()

def get_next_ticket_number(guild_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT COUNT(*) as count FROM tickets WHERE guild_id = ?', (str(guild_id),))
    count = cursor.fetchone()['count']
    conn.close()
    return count + 1

def create_ticket(server_id, ticket_number, channel_id, user_id, user_name, category):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO tickets (guild_id, channel_id, user_id, user_name, category)
        VALUES (?, ?, ?, ?, ?)
    ''', (str(server_id), str(channel_id), str(user_id), user_name, category))
    conn.commit()
    conn.close()

def get_user_tickets(guild_id, user_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT channel_id FROM tickets
        WHERE guild_id = ? AND user_id = ? AND status = 'open'
    ''', (str(guild_id), str(user_id)))
    rows = cursor.fetchall()
    conn.close()
    return [{'channel_id': row['channel_id']} for row in rows]

def get_ticket_by_channel(channel_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM tickets WHERE channel_id = ?', (str(channel_id),))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def close_ticket(channel_id, closed_by):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE tickets SET status = 'closed', closed_at = CURRENT_TIMESTAMP, closed_by = ?
        WHERE channel_id = ?
    ''', (str(closed_by), str(channel_id)))
    conn.commit()
    conn.close()

def claim_ticket(channel_id, user_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE tickets SET claimed_by = ?
        WHERE channel_id = ?
    ''', (str(user_id), str(channel_id)))
    conn.commit()
    conn.close()

def unclaim_ticket(channel_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE tickets SET claimed_by = NULL
        WHERE channel_id = ?
    ''', (str(channel_id),))
    conn.commit()
    conn.close()

def get_server_ticket_panels(guild_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM ticket_panels WHERE guild_id = ? ORDER BY panel_number', (str(guild_id),))
    rows = cursor.fetchall()
    conn.close()
    panels = []
    for row in rows:
        panel = dict(row)
        if panel['options']:
            panel['options'] = json.loads(panel['options'])
        panels.append(panel)
    return panels

def save_ticket_panel(guild_id, panel_number, data):
    conn = get_db_connection()
    cursor = conn.cursor()
    options_json = json.dumps(data.get('options', []))
    cursor.execute('''
        INSERT OR REPLACE INTO ticket_panels (
            guild_id, panel_number, panel_name, channel_id, message_id,
            message_type, content, embed_title, embed_description, embed_color,
            image_url, thumbnail_url, interaction_type, menu_placeholder, options
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        str(guild_id), panel_number, data.get('panel_name'), data.get('channel_id'), data.get('message_id'),
        data.get('message_type'), data.get('content'), data.get('embed_title'),
        data.get('embed_description'), data.get('embed_color'), data.get('image_url'),
        data.get('thumbnail_url'), data.get('interaction_type'), data.get('menu_placeholder'), options_json
    ))
    conn.commit()
    conn.close()
    return True

# ========== دوال التنظيف ==========
def clean_old_tickets(days=10):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        DELETE FROM tickets
        WHERE status = 'closed' AND julianday('now') - julianday(closed_at) > ?
    ''', (days,))
    count = cursor.rowcount
    conn.commit()
    conn.close()
    return count

def clean_all_old_data():
    total = 0
    total += clean_old_tickets(10)
    return total

def vacuum_database():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('VACUUM')
    conn.close()

# ========== دوال تسجيل الأوامر ==========
def log_command(guild_id, user_id, command, target=None, reason=None):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO command_logs (guild_id, user_id, command, target, reason)
        VALUES (?, ?, ?, ?, ?)
    ''', (str(guild_id), str(user_id), command, str(target) if target else None, reason))
    conn.commit()
    conn.close()

# ========== دوال الكتم (للتوافق) ==========

# ========== دوال الردود التلقائية ==========

def create_auto_replies_table():
    """إنشاء جدول الردود التلقائية إذا مش موجود"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS auto_replies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id TEXT NOT NULL,
            trigger TEXT NOT NULL,
            response TEXT NOT NULL,
            match_type TEXT DEFAULT 'contains',
            image_url TEXT,
            allowed_roles TEXT,
            denied_roles TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

# تنفيذ الأمر مرة واحدة عند التحميل
create_auto_replies_table()

def get_auto_replies(guild_id):
    """جلب كل الردود التلقائية لسيرفر معين"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM auto_replies WHERE guild_id = ? ORDER BY id', (str(guild_id),))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def add_auto_reply(guild_id, trigger, response, match_type='contains', image_url='', allowed_roles='', denied_roles=''):
    """إضافة رد تلقائي جديد"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO auto_replies (guild_id, trigger, response, match_type, image_url, allowed_roles, denied_roles)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (str(guild_id), trigger, response, match_type, image_url, allowed_roles, denied_roles))
    conn.commit()
    conn.close()
    return True

def update_auto_reply(reply_id, trigger, response, match_type, image_url, allowed_roles, denied_roles):
    """تحديث رد تلقائي موجود"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE auto_replies 
        SET trigger = ?, response = ?, match_type = ?, image_url = ?, allowed_roles = ?, denied_roles = ?
        WHERE id = ?
    ''', (trigger, response, match_type, image_url, allowed_roles, denied_roles, reply_id))
    conn.commit()
    conn.close()
    return True

def delete_auto_reply(reply_id):
    """مسح رد تلقائي"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM auto_replies WHERE id = ?', (reply_id,))
    conn.commit()
    conn.close()
    return True

def check_aliases_in_db(guild_id):
    """دالة للتأكد من الاختصارات المخزنة في قاعدة البيانات"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT command_name, aliases FROM command_settings 
        WHERE guild_id = ? AND aliases != ''
    ''', (str(guild_id),))
    
    rows = cursor.fetchall()
    conn.close()
    
    print(f"🔍 البحث في قاعدة البيانات للسيرفر {guild_id}:")
    if rows:
        for row in rows:
            print(f"📌 الأمر: {row['command_name']} - الاختصارات: {row['aliases']}")
        return rows
    else:
        print("❌ لا توجد اختصارات محفوظة في قاعدة البيانات")
        return []


# ========== أوامر Chests ==========

def add_chest_command(guild_id, command_type, user_id):
    """إضافة أمر من Chests لينفذه البوت"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS chest_commands (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id TEXT NOT NULL,
            command_type TEXT NOT NULL,
            user_id TEXT NOT NULL,
            status TEXT DEFAULT 'pending',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    cursor.execute('''
        INSERT INTO chest_commands (guild_id, command_type, user_id)
        VALUES (?, ?, ?)
    ''', (str(guild_id), command_type, str(user_id)))
    conn.commit()
    conn.close()
    return True

def get_pending_chest_commands():
    """جلب الأوامر المعلقة لتنفيذها"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT * FROM chest_commands 
        WHERE status = 'pending' 
        ORDER BY id
    ''')
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def update_chest_command_status(command_id, status):
    """تحديث حالة الأمر"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE chest_commands 
        SET status = ? 
        WHERE id = ?
    ''', (status, command_id))
    conn.commit()
    conn.close()
    return True

# ========== Embed Builder ==========

def create_embeds_table():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS embed_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id TEXT NOT NULL,
            channel_id TEXT NOT NULL,
            embed_title TEXT,
            embed_description TEXT,
            embed_color TEXT DEFAULT '#5865F2',
            embed_image TEXT,
            embed_thumbnail TEXT,
            buttons TEXT,  -- JSON array for buttons
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

create_embeds_table()

def get_guild_embeds(guild_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM embed_messages WHERE guild_id = ? ORDER BY id', (str(guild_id),))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def save_embed(guild_id, channel_id, embed_data, buttons):
    conn = get_db_connection()
    cursor = conn.cursor()
    import json
    cursor.execute('''
        INSERT INTO embed_messages (guild_id, channel_id, embed_title, embed_description, embed_color, embed_image, embed_thumbnail, buttons)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        str(guild_id),
        str(channel_id),
        embed_data.get('title'),
        embed_data.get('description'),
        embed_data.get('color', '#5865F2'),
        embed_data.get('image'),
        embed_data.get('thumbnail'),
        json.dumps(buttons)
    ))
    conn.commit()
    conn.close()
    return True

def delete_embed(embed_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM embed_messages WHERE id = ?', (embed_id,))
    conn.commit()
    conn.close()
    return True


# ========== Embed Queue ==========

def add_embed_to_queue(guild_id, channel_id, embed_data):
    """إضافة إيمبد لقائمة الانتظار عشان البوت ينفذه"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS embed_queue (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id TEXT NOT NULL,
            channel_id TEXT NOT NULL,
            embed_data TEXT NOT NULL,
            status TEXT DEFAULT 'pending',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    cursor.execute('''
        INSERT INTO embed_queue (guild_id, channel_id, embed_data)
        VALUES (?, ?, ?)
    ''', (str(guild_id), str(channel_id), json.dumps(embed_data)))
    conn.commit()
    conn.close()
    return True

def get_pending_embeds():
    """جلب الإيمبدات المعلقة"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT * FROM embed_queue 
        WHERE status = 'pending' 
        ORDER BY id
    ''')
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def update_embed_status(embed_id, status):
    """تحديث حالة الإيمبد"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE embed_queue 
        SET status = ? 
        WHERE id = ?
    ''', (status, embed_id))
    conn.commit()
    conn.close()
    return True

# ========== التنظيف التلقائي ==========

def clean_closed_tickets(days=30):
    """حذف التذاكر المغلقة الأقدم من كذا يوم"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        DELETE FROM tickets 
        WHERE status = 'closed' 
        AND julianday('now') - julianday(closed_at) > ?
    ''', (days,))
    deleted = cursor.rowcount
    conn.commit()
    conn.close()
    if deleted > 0:
        print(f"🧹 تم حذف {deleted} تذكرة مغلقة أقدم من {days} يوم")
    return deleted

def clean_command_logs(days=30):
    """حذف سجلات الأوامر الأقدم من كذا يوم"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        DELETE FROM command_logs 
        WHERE julianday('now') - julianday(used_at) > ?
    ''', (days,))
    deleted = cursor.rowcount
    conn.commit()
    conn.close()
    if deleted > 0:
        print(f"🧹 تم حذف {deleted} سجل أمر أقدم من {days} يوم")
    return deleted

def vacuum_database():
    """تفريغ قاعدة البيانات (تصغير الحجم)"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('VACUUM')
    conn.close()
    print("🧹 تم تفريغ قاعدة البيانات")
    return True

# ========== Giveaways ==========

def create_giveaway(guild_id, channel_id, prize, winners, duration, hosted_by):
    """إنشاء قيف اوي جديد"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS giveaways (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id TEXT NOT NULL,
            channel_id TEXT NOT NULL,
            message_id TEXT,
            prize TEXT NOT NULL,
            winners INTEGER DEFAULT 1,
            end_time DATETIME NOT NULL,
            hosted_by TEXT NOT NULL,
            entrants TEXT DEFAULT '',
            status TEXT DEFAULT 'running',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    end_time = datetime.now() + timedelta(seconds=duration)
    
    cursor.execute('''
        INSERT INTO giveaways (guild_id, channel_id, prize, winners, end_time, hosted_by)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (str(guild_id), str(channel_id), prize, winners, end_time, str(hosted_by)))
    
    giveaway_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return giveaway_id

def is_muted(user_id, guild_id):
    return False

def add_mute(user_id, guild_id, duration, reason):
    pass

def remove_mute(user_id, guild_id):
    pass
