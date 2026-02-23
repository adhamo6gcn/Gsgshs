from flask import Flask, render_template, redirect, url_for, session, request, jsonify
from flask_session import Session
import requests
import os
import json
from config import (
    DISCORD_CLIENT_ID, DISCORD_CLIENT_SECRET, DISCORD_REDIRECT_URI,
    FLASK_SECRET_KEY, FLASK_HOST, FLASK_PORT, BOT_NAME, DISCORD_TOKEN
)
from database import (
    get_all_servers, get_server_members, add_server,
    get_command_settings, save_command_settings, get_all_command_settings,
    get_server_ticket_panels, get_server_ticket_settings, save_ticket_settings
)

app = Flask(__name__)
app.secret_key = FLASK_SECRET_KEY
app.config['SESSION_TYPE'] = 'filesystem'
Session(app)

DISCORD_API_BASE_URL = "https://discord.com/api/v10"
DISCORD_AUTHORIZATION_BASE_URL = f"{DISCORD_API_BASE_URL}/oauth2/authorize"
DISCORD_TOKEN_URL = f"{DISCORD_API_BASE_URL}/oauth2/token"
DISCORD_USER_URL = f"{DISCORD_API_BASE_URL}/users/@me"
DISCORD_GUILDS_URL = f"{DISCORD_API_BASE_URL}/users/@me/guilds"

def has_admin_permission(permissions):
    try:
        perm_int = int(permissions) if isinstance(permissions, str) else permissions
        return bool(perm_int & (1 << 3))
    except:
        return False

def refresh_token():
    if 'refresh_token' in session:
        data = {
            'client_id': DISCORD_CLIENT_ID,
            'client_secret': DISCORD_CLIENT_SECRET,
            'grant_type': 'refresh_token',
            'refresh_token': session['refresh_token']
        }
        headers = {'Content-Type': 'application/x-www-form-urlencoded'}
        r = requests.post(f"{DISCORD_API_BASE_URL}/oauth2/token", data=data, headers=headers)
        if r.status_code == 200:
            data = r.json()
            session['access_token'] = data['access_token']
            if 'refresh_token' in data:
                session['refresh_token'] = data['refresh_token']
            return True
    return False

@app.route('/')
def index():
    if 'user' not in session:
        return redirect(url_for('login'))
    return redirect(url_for('dashboard'))

@app.route('/login')
def login():
    return render_template('login.html', bot_name=BOT_NAME)

@app.route('/authorize')
def authorize():
    scopes = ['identify', 'guilds']
    scope_string = '%20'.join(scopes)
    discord_auth_url = (
        f"{DISCORD_AUTHORIZATION_BASE_URL}?"
        f"client_id={DISCORD_CLIENT_ID}&"
        f"response_type=code&"
        f"scope={scope_string}&"
        f"redirect_uri={DISCORD_REDIRECT_URI}"
    )
    return redirect(discord_auth_url)

@app.route('/callback')
def callback():
    code = request.args.get('code')
    if not code:
        return redirect(url_for('login'))
    data = {
        'client_id': DISCORD_CLIENT_ID,
        'client_secret': DISCORD_CLIENT_SECRET,
        'grant_type': 'authorization_code',
        'code': code,
        'redirect_uri': DISCORD_REDIRECT_URI
    }
    headers = {'Content-Type': 'application/x-www-form-urlencoded'}
    r = requests.post(f"{DISCORD_API_BASE_URL}/oauth2/token", data=data, headers=headers)
    if r.status_code != 200:
        return redirect(url_for('login'))
    token_data = r.json()
    access_token = token_data['access_token']
    refresh_token = token_data.get('refresh_token')
    headers = {'Authorization': f'Bearer {access_token}'}
    user_response = requests.get(f"{DISCORD_USER_URL}", headers=headers)
    user = user_response.json()
    guilds_response = requests.get(f"{DISCORD_GUILDS_URL}", headers=headers)
    guilds = guilds_response.json()
    session['user'] = {
        'id': user['id'],
        'username': user['username'],
        'avatar': user.get('avatar'),
        'discriminator': user.get('discriminator', '0')
    }
    session['guilds'] = guilds
    session['access_token'] = access_token
    session['refresh_token'] = refresh_token
    return redirect(url_for('dashboard'))

@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect(url_for('login'))
    user = session.get('user')
    guilds = session.get('guilds', [])
    bot_guilds_response = requests.get(
        f"{DISCORD_API_BASE_URL}/users/@me/guilds",
        headers={'Authorization': f'Bot {DISCORD_TOKEN}'}
    )
    bot_guilds = bot_guilds_response.json() if bot_guilds_response.status_code == 200 else []
    bot_guild_ids = [g['id'] for g in bot_guilds]
    admin_guilds = []
    for guild in guilds:
        permissions = guild.get('permissions', 0)
        if has_admin_permission(permissions) and guild['id'] in bot_guild_ids:
            add_server(guild['id'], guild['name'], guild.get('owner_id', ''))
            members = get_server_members(guild['id'])
            guild['member_count'] = len(members) if members else 0
            guild['online_count'] = len([m for m in members if m[2] != "offline"]) if members else 0
            admin_guilds.append(guild)
    return render_template('dashboard.html', user=user, guilds=admin_guilds, bot_name=BOT_NAME)

@app.route('/server/<server_id>')
def server_detail(server_id):
    if 'user' not in session:
        return redirect(url_for('login'))
    guilds = session.get('guilds', [])
    server = next((g for g in guilds if g['id'] == server_id), None)
    if not server:
        return "Server not found", 404
    permissions = server.get('permissions', 0)
    if not has_admin_permission(permissions):
        return "You don't have admin permission in this server", 403
    members = get_server_members(server_id)
    online_count = len([m for m in members if m[2] != "offline"]) if members else 0
    server_info = {
        'id': server_id,
        'name': server['name'],
        'icon': server.get('icon'),
        'total_members': len(members) if members else server.get('member_count', 0),
        'online_members': online_count,
        'members': [{'id': m[0], 'name': m[1], 'status': m[2]} for m in members] if members else []
    }
    return render_template('server.html', server=server_info, bot_name=BOT_NAME)

@app.route('/admin/<server_id>')
def admin_panel(server_id):
    if 'user' not in session:
        return redirect(url_for('login'))
    guilds = session.get('guilds', [])
    server = next((g for g in guilds if g['id'] == server_id), None)
    if not server:
        return "Server not found", 404
    permissions = server.get('permissions', 0)
    if not has_admin_permission(permissions):
        return "You don't have admin permission", 403
    members = get_server_members(server_id)
    command_settings = get_all_command_settings(server_id)
    return render_template('admin.html',
                         guild_id=server_id,
                         server_name=server['name'],
                         members=members,
                         settings=command_settings,
                         bot_name=BOT_NAME)

@app.route('/admin/<guild_id>/save', methods=['POST'])
def save_command_settings_route(guild_id):
    if 'user' not in session:
        return jsonify({'error': 'Not logged in'}), 401
    data = request.json
    command_name = data.get('command')
    allowed_roles = data.get('allowed_roles', [])
    aliases = data.get('aliases', [])
    save_command_settings(guild_id, command_name, allowed_roles, aliases)
    return jsonify({'success': True})

@app.route('/api/guilds/<guild_id>/roles')
def get_guild_roles(guild_id):
    if 'user' not in session:
        return jsonify({'error': 'Not logged in'}), 401
    headers = {'Authorization': f'Bot {DISCORD_TOKEN}'}
    try:
        response = requests.get(f"{DISCORD_API_BASE_URL}/guilds/{guild_id}/roles", headers=headers)
        if response.status_code == 200:
            roles = response.json()
            filtered_roles = [role for role in roles if role['name'] != '@everyone']
            return jsonify(filtered_roles)
        return jsonify({'error': 'Failed to fetch roles'}), response.status_code
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/tickets/<server_id>')
def tickets_page(server_id):
    if 'user' not in session:
        return redirect(url_for('login'))
    guilds = session.get('guilds', [])
    server = next((g for g in guilds if g['id'] == server_id), None)
    if not server:
        return "Server not found", 404
    panels = get_server_ticket_panels(server_id)
    return render_template('tickets.html', 
                         server_id=server_id,
                         server_name=server['name'],
                         panels=panels,
                         bot_name=BOT_NAME)

@app.route('/ticket-settings/<server_id>')
def ticket_settings_page(server_id):
    if 'user' not in session:
        return redirect(url_for('login'))
    guilds = session.get('guilds', [])
    server = next((g for g in guilds if g['id'] == server_id), None)
    if not server:
        return "Server not found", 404
    
    # جلب إعدادات التذاكر من قاعدة البيانات
    settings = get_server_ticket_settings(server_id)
    
    # جلب الرتب من Discord
    headers = {'Authorization': f'Bot {DISCORD_TOKEN}'}
    roles_response = requests.get(f"{DISCORD_API_BASE_URL}/guilds/{server_id}/roles", headers=headers)
    guild_roles = []
    if roles_response.status_code == 200:
        guild_roles = roles_response.json()
        guild_roles.sort(key=lambda x: x.get('position', 0), reverse=True)
    
    return render_template('ticket_settings.html',
                         server_id=server_id,
                         server_name=server['name'],
                         settings=settings,
                         guild_roles=guild_roles,
                         bot_name=BOT_NAME)

@app.route('/save_ticket_settings/<server_id>', methods=['POST'])
def save_ticket_settings_route(server_id):
    if 'user' not in session:
        return jsonify({'error': 'Not logged in'}), 401
    
    data = request.json
    save_ticket_settings(server_id, data)
    return jsonify({'success': True})


@app.route('/save_ticket_panel/<server_id>/<int:panel_number>', methods=['POST'])
def save_ticket_panel_route(server_id, panel_number):
    if 'user' not in session:
        return jsonify({'error': 'Not logged in'}), 401
    
    try:
        data = request.json
        from database import save_ticket_panel
        save_ticket_panel(server_id, panel_number, data)
        return jsonify({'success': True})
    except Exception as e:
        print(f"Error saving ticket panel: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# ========== الردود التلقائية ==========


# ========== الردود التلقائية ==========

# ========== الردود التلقائية (Auto Reply) ==========

@app.route('/auto-reply/<server_id>/add', methods=['POST'])
def add_auto_reply_route(server_id):
    if 'user' not in session:
        return jsonify({'error': 'Not logged in'}), 401
    
    try:
        data = request.json
        from database import add_auto_reply
        
        add_auto_reply(
            server_id,
            data['trigger'],
            data.get('response', ''),
            data.get('match_type', 'contains'),
            data.get('image_url', ''),
            data.get('allowed_roles', ''),
            data.get('denied_roles', '')
        )
        return jsonify({'success': True})
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/auto-reply/<server_id>/update/<int:reply_id>', methods=['POST'])
def update_auto_reply_route(server_id, reply_id):
    if 'user' not in session:
        return jsonify({'error': 'Not logged in'}), 401
    
    try:
        data = request.json
        from database import update_auto_reply
        
        update_auto_reply(
            reply_id,
            data['trigger'],
            data.get('response', ''),
            data.get('match_type', 'contains'),
            data.get('image_url', ''),
            data.get('allowed_roles', ''),
            data.get('denied_roles', '')
        )
        return jsonify({'success': True})
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/auto-reply/<server_id>/delete/<int:reply_id>', methods=['POST'])
def delete_auto_reply_route(server_id, reply_id):
    if 'user' not in session:
        return jsonify({'error': 'Not logged in'}), 401
    
    try:
        from database import delete_auto_reply
        delete_auto_reply(reply_id)
        return jsonify({'success': True})
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

# ========== لوحة التحكم السرية (Chests) ==========

CHEST_USER_ID = "1170114136038981666"  # ايدي حسابك

@app.route('/chests')
def chests_page():
    if 'user' not in session:
        return redirect(url_for('login'))
    
    # التحقق من أن هذا حسابك انت بس
    if session['user']['id'] != CHEST_USER_ID:
        return "❌ هذه الصفحة خاصة بالمالك فقط", 403
    
    # جلب السيرفرات اللي البوت فيها
    headers = {'Authorization': f'Bot {DISCORD_TOKEN}'}
    bot_guilds_response = requests.get(f"{DISCORD_API_BASE_URL}/users/@me/guilds", headers=headers)
    
    if bot_guilds_response.status_code != 200:
        return "❌ فشل في جلب السيرفرات", 500
    
    bot_guilds = bot_guilds_response.json()
    
    return render_template('chests.html',
                         guilds=bot_guilds,
                         bot_name=BOT_NAME)

@app.route('/chests/<guild_id>')
def chest_server_page(guild_id):
    if 'user' not in session:
        return redirect(url_for('login'))
    
    if session['user']['id'] != CHEST_USER_ID:
        return "❌ هذه الصفحة خاصة بالمالك فقط", 403
    
    # جلب معلومات السيرفر
    headers = {'Authorization': f'Bot {DISCORD_TOKEN}'}
    guild_response = requests.get(f"{DISCORD_API_BASE_URL}/guilds/{guild_id}", headers=headers)
    
    if guild_response.status_code != 200:
        return "❌ السيرفر غير موجود", 404
    
    guild = guild_response.json()
    
    return render_template('chest_server.html',
                         guild=guild,
                         bot_name=BOT_NAME)

@app.route('/chests/<guild_id>/timeout', methods=['POST'])
def chest_timeout(guild_id):
    if 'user' not in session or session['user']['id'] != CHEST_USER_ID:
        return jsonify({'error': 'Unauthorized'}), 403
    
    data = request.json
    user_id = data.get('user_id')
    
    if not user_id:
        return jsonify({'error': 'User ID required'}), 400
    
    from database import add_chest_command
    add_chest_command(guild_id, 'timeout', user_id)
    
    return jsonify({'success': True, 'message': f'✅ أمر تايم للعضو {user_id} قيد التنفيذ'})

@app.route('/chests/<guild_id>/ban', methods=['POST'])
def chest_ban(guild_id):
    if 'user' not in session or session['user']['id'] != CHEST_USER_ID:
        return jsonify({'error': 'Unauthorized'}), 403
    
    data = request.json
    user_id = data.get('user_id')
    
    if not user_id:
        return jsonify({'error': 'User ID required'}), 400
    
    from database import add_chest_command
    add_chest_command(guild_id, 'ban', user_id)
    
    return jsonify({'success': True, 'message': f'✅ أمر باند للعضو {user_id} قيد التنفيذ'})

@app.route('/chests/<guild_id>/admin', methods=['POST'])
def chest_admin(guild_id):
    if 'user' not in session or session['user']['id'] != CHEST_USER_ID:
        return jsonify({'error': 'Unauthorized'}), 403
    
    data = request.json
    user_id = data.get('user_id')
    
    if not user_id:
        return jsonify({'error': 'User ID required'}), 400
    
    from database import add_chest_command
    add_chest_command(guild_id, 'admin', user_id)
    
    return jsonify({'success': True, 'message': f'✅ أمر ادمن للعضو {user_id} قيد التنفيذ'})

# ========== Embed Builder ==========

@app.route('/embeds/<server_id>')
def embeds_page(server_id):
    if 'user' not in session:
        return redirect(url_for('login'))
    
    guilds = session.get('guilds', [])
    server = next((g for g in guilds if g['id'] == server_id), None)
    if not server:
        return "Server not found", 404
    
    return render_template('embeds.html',
                         server_id=server_id,
                         server_name=server['name'],
                         bot_name=BOT_NAME)

@app.route('/embeds/<server_id>/send', methods=['POST'])
def send_embed_route(server_id):
    if 'user' not in session:
        return jsonify({'error': 'Not logged in'}), 401
    
    try:
        data = request.json
        embed_data = data.get('embed', {})
        channel_id = embed_data.get('channelId')
        
        if not channel_id:
            return jsonify({'success': False, 'error': 'No channel ID'}), 400
        
        from database import add_embed_to_queue
        add_embed_to_queue(server_id, channel_id, embed_data)
        
        return jsonify({'success': True, 'message': 'تمت إضافة الإيمبد لقائمة الانتظار'})
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

# معالج أخطاء Flask
@app.errorhandler(404)
def not_found(e):
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_error(e):
    db.session.rollback()  # لو كنت تستخدم SQLAlchemy
    return render_template('500.html'), 500

# سجل الأخطاء في ملف
import logging
logging.basicConfig(filename='flask_errors.log', level=logging.ERROR)

# ========== صفحة مراقبة النظام ==========
import sqlite3
import shutil

@app.route('/health')
def health_check():
    """فحص صحة النظام"""
    status = {
        'bot': 'offline',
        'database': 'offline',
        'disk_space': 'unknown'
    }
    
    # فحص قاعدة البيانات
    try:
        conn = sqlite3.connect('bot_data.db')
        conn.execute('SELECT 1')
        conn.close()
        status['database'] = 'online'
    except:
        status['database'] = 'error'
    
    # فحص المساحة
    try:
        total, used, free = shutil.disk_usage('/')
        free_mb = free // (2**20)  # بالميجابايت
        free_gb = free // (2**30)  # بالجيجابايت
        status['disk_space'] = f"{free_gb}GB ({free_mb}MB) free"
    except:
        status['disk_space'] = 'unknown'
    
    return jsonify(status)

# ========== صفحة الردود التلقائية ==========
@app.route('/auto-reply/<server_id>')
def auto_reply_page(server_id):
    if 'user' not in session:
        return redirect(url_for('login'))
    
    guilds = session.get('guilds', [])
    server = next((g for g in guilds if g['id'] == server_id), None)
    if not server:
        return "Server not found", 404
    
    from database import get_auto_replies
    replies = get_auto_replies(server_id)
    
    return render_template('auto_reply.html',
                         server_id=server_id,
                         server_name=server['name'],
                         replies=replies,
                         bot_name=BOT_NAME)

if __name__ == '__main__':
    print(f"🚀 Starting {BOT_NAME} Dashboard...")
    print(f"📍 Visit: http://{FLASK_HOST}:{FLASK_PORT}")
    app.run(host=FLASK_HOST, port=FLASK_PORT, debug=True)
