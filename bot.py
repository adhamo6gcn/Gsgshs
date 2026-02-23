import discord
from discord.ext import commands, tasks
from discord import app_commands
from config import DISCORD_TOKEN, BOT_PREFIX, BOT_NAME
from database import (
    add_server, add_member, get_server_members,
    get_server_ticket_panels, get_next_ticket_number,
    create_ticket, get_server_ticket_settings,
    save_ticket_settings, get_user_tickets, close_ticket, claim_ticket, unclaim_ticket,
    add_warning, get_user_warnings, get_ticket_by_channel,
    log_command, get_command_settings, save_command_settings,
    is_muted, add_mute, remove_mute,
    get_all_command_settings
)
from discord.ext import commands, tasks  # <-- لازم tasks تكون موجودة
import json
import asyncio
from datetime import datetime, timedelta

aliases_cache = {}
commands_cache = {}

import discord
from discord.ext import commands, tasks
from discord import app_commands
from config import DISCORD_TOKEN, BOT_PREFIX, BOT_NAME
from database import (
    add_server, add_member, get_server_members,
    get_server_ticket_panels, get_next_ticket_number,
    create_ticket, get_server_ticket_settings,
    save_ticket_settings, get_user_tickets, close_ticket, claim_ticket, unclaim_ticket,
    add_warning, get_user_warnings, get_ticket_by_channel,
    log_command, get_command_settings, save_command_settings,
    is_muted, add_mute, remove_mute,
    get_all_command_settings
)
import json
import asyncio
from datetime import datetime, timedelta

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
bot = commands.Bot(command_prefix="!", intents=intents)

# ========== دوال مساعدة ==========
def check_permission(member, required_role_ids=None, required_perms=None):
    """التحقق من صلاحيات المستخدم"""
    
    # المالك عنده كل حاجة
    if member == member.guild.owner:
        return True
    
    # تحقق من الرتب
    if required_role_ids:
        member_roles = [str(r.id) for r in member.roles]
        if not any(r in member_roles for r in required_role_ids):
            return False
    
    # تحقق من الصلاحيات
    if required_perms:
        for perm in required_perms:
            if not getattr(member.guild_permissions, perm, False):
                return False
    
    return True

aliases_cache = {}
commands_cache = {}

# ... باقي الكود ...


async def load_aliases(guild_id):
    # مش بنحمل من قاعدة البيانات خلاص
    aliases_cache[guild_id] = {
        # أوامر ban
        'بان': 'ban',
        'بانكاي': 'ban', 
        'حظر': 'ban',
        'باند': 'ban',
        
        # أوامر unban
        'فك_حظر': 'unban',
        'مسامح': 'unban',
        
        # أوامر kick
        'كيك': 'kick',
        'طير': 'kick',
        'طرد': 'kick',
        
        # أوامر vkick
        'برا': 'vkick',
        
        # أوامر timeout
        'تايم': 'timeout',
        'اسكت': 'timeout',
        'اخرس': 'timeout',
        'اص': 'timeout',
        
        # أوامر untimeout
        'فك': 'untimeout',
        'تكلم': 'untimeout',
        'الغ_الكتم': 'untimeout',
        
        # أوامر clear
        'مسح': 'clear',
        'حذف': 'clear',
        'م': 'clear',
        
        # أوامر lock
        'ق': 'lock',
        'قفل': 'lock',
        
        # أوامر unlock
        'ف': 'unlock',
        'فتح': 'unlock',
        
        # أوامر role_give
        'اعطاء': 'role_give',
        'خذ': 'role_give',
        'اعطي': 'role_give',
        'give': 'role_give',
        
        # أوامر role_remove
        'ازالة': 'role_remove',
        'خذ_من': 'role_remove',
        'remove': 'role_remove',
        
        # أوامر warn
        'ت': 'warn',
        'تحذير': 'warn',
        'ارن': 'warn',
        
        # أوامر warnings
        'تحذيرات': 'warnings',
    }
    print(f"📝 تم تحميل {len(aliases_cache[guild_id])} اختصار للسيرفر {guild_id}")
intents = discord.Intents.default()
intents.members = True
intents.message_content = True
intents.presences = True
intents.guilds = True
intents.moderation = True

bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)

@bot.event
async def setup_hook():
	try:
		await bot.tree.sync()
		print(f"✅ تم تسجيل {len(bot.tree.get_commands())} أمر عمودي")
	except Exception as e:
		print(f"❌ خطأ في تسجيل الأوامر: {e}")

@bot.event
async def on_ready():
    print(f"✅ {BOT_NAME} تم التشغيل! ({bot.user})")
    print(f"📊 البوت في {len(bot.guilds)} سيرفر")
    
    # تسجيل أوامر Slash
    try:
        synced = await bot.tree.sync()
        print(f"✅ تم تسجيل {len(synced)} أمر Slash")
    except Exception as e:
        print(f"❌ خطأ في تسجيل الأوامر: {e}")

    for guild in bot.guilds:
        add_server(str(guild.id), guild.name, str(guild.owner_id))
        for member in guild.members:
            status = str(member.status)
            add_member(str(member.id), str(guild.id), member.name, status)

    update_members_status.start()
    auto_clean_all.start()
    process_chest_commands.start()
@tasks.loop(minutes=1)
async def update_members_status():
	for guild in bot.guilds:
		for member in guild.members:
			status = str(member.status)
			add_member(str(member.id), str(guild.id), member.name, status)

@tasks.loop(hours=24)
async def auto_clean_all():
    """تنظيف تلقائي يومي (بدون مسح التحذيرات)"""
    try:
        from database import clean_closed_tickets, clean_command_logs, vacuum_database
        import os
        from datetime import datetime
        
        # 1. حجم قبل التنظيف
        size_before = os.path.getsize('bot_data.db') / (1024 * 1024)
        
        # 2. تنظيف التذاكر المغلقة الأقدم من 30 يوم
        tickets = clean_closed_tickets(30)
        
        # 3. تنظيف سجلات الأوامر الأقدم من 30 يوم
        logs = clean_command_logs(30)
        
        # 4. تفريغ قاعدة البيانات (لو اتحذف حاجة)
        if tickets > 0 or logs > 0:
            vacuum_database()
        
        # 5. حجم بعد التنظيف
        size_after = os.path.getsize('bot_data.db') / (1024 * 1024)
        saved_mb = size_before - size_after
        
        # 6. تسجيل النتيجة
        if tickets > 0 or logs > 0:
            print(f"🧹 {datetime.now().strftime('%Y-%m-%d %H:%M')}")
            print(f"   🗑️ تذاكر محذوفة: {tickets}")
            print(f"   📝 سجلات أوامر محذوفة: {logs}")
            print(f"   💾 وفرت: {saved_mb:.2f} MB")
            print(f"   📊 الحجم الجديد: {size_after:.2f} MB")
            
    except Exception as e:
        print(f"❌ خطأ في التنظيف التلقائي: {e}")
@bot.event
async def on_guild_join(guild):
	add_server(str(guild.id), guild.name, str(guild.owner_id))
	for member in guild.members:
		status = str(member.status)
		add_member(str(member.id), str(guild.id), member.name, status)

@bot.event
async def on_member_join(member):
	add_member(str(member.id), str(member.guild.id), member.name, str(member.status))

@bot.event
async def on_member_update(before, after):
	if before.status != after.status:
		add_member(str(after.id), str(after.guild.id), after.name, str(after.status))

@bot.event
async def on_member_remove(member):
	print(f"👋 {member.name} left {member.guild.name}")

@bot.event
async def on_message(message):
    if message.author.bot:
        return

    guild_id = str(message.guild.id)

    # ========== الردود التلقائية ==========
    try:
        from database import get_auto_replies
        replies = get_auto_replies(guild_id)
        
        for reply in replies:
            should_reply = False
            trigger = reply['trigger'].lower()
            content = message.content.lower()
            
            # نوع البحث
            if reply['match_type'] == 'exact':
                if content == trigger:
                    should_reply = True
            else:  # contains
                if trigger in content:
                    should_reply = True
            
            if should_reply:
                # التحقق من الرتب
                user_roles = [str(role.id) for role in message.author.roles]
                
                # الرتب الممنوعة (Denied)
                if reply['denied_roles']:
                    denied = reply['denied_roles'].split(',')
                    if any(role in denied for role in user_roles):
                        should_reply = False
                
                # الرتب المسموحة (Allowed)
                if reply['allowed_roles']:
                    allowed = reply['allowed_roles'].split(',')
                    if not any(role in allowed for role in user_roles):
                        should_reply = False
                
                if should_reply:
                    # تجهيز الرد
                    response_text = reply['response']
                    image_url = reply.get('image_url', '')
                    
                    # تحقق إذا كان في @reply
                    should_reply_to_message = '@reply' in response_text
                    
                    # نظف النص من @reply
                    response_text = response_text.replace('@reply', '')
                    
                    # بدل @user بالمنشن
                    response_text = response_text.replace('@user', message.author.mention)
                    
                    # نظف المسافات الزيادة
                    response_text = response_text.strip()

                    # ===== نظام الإرسال الجديد =====
                    # الحالة 1: في رد نصي وفي صورة
                    if response_text and image_url:
                        content = f"{response_text}\n{image_url}"
                        if should_reply_to_message:
                            await message.reply(content)
                        else:
                            await message.channel.send(content)
                    
                    # الحالة 2: في رد نصي بس (من غير صورة)
                    elif response_text:
                        if should_reply_to_message:
                            await message.reply(response_text)
                        else:
                            await message.channel.send(response_text)
                    
                    # الحالة 3: في صورة بس (من غير رد نصي)
                    elif image_url:
                        if should_reply_to_message:
                            await message.reply(image_url)
                        else:
                            await message.channel.send(image_url)
                    
                    print(f"🤖 تم الرد التلقائي: {reply['trigger']}")
                    break
                    
    except Exception as e:
        print(f"❌ خطأ في الردود التلقائية: {e}")

    # ========== الأوامر والاختصارات ==========
    if guild_id not in aliases_cache:
        await load_aliases(guild_id)

    content = message.content.strip()
    if content.startswith("!"):
        cmd_parts = content.split()
        main_cmd = cmd_parts[0][1:].lower()

        original_command = aliases_cache.get(guild_id, {}).get(main_cmd)

        if original_command:
            cmd_parts[0] = '!' + original_command
            message.content = ' '.join(cmd_parts)
            print(f"🔄 تم تحويل '{main_cmd}' إلى '{original_command}'")

            ctx = await bot.get_context(message)
            if ctx.command:
                await bot.invoke(ctx)
                return

        await bot.process_commands(message)
    # ========== الأوامر والاختصارات ==========
    if guild_id not in aliases_cache:
        await load_aliases(guild_id)

    content = message.content.strip()
    if content.startswith("!"):
        cmd_parts = content.split()
        main_cmd = cmd_parts[0][1:].lower()

        original_command = aliases_cache.get(guild_id, {}).get(main_cmd)

        if original_command:
            cmd_parts[0] = '!' + original_command
            message.content = ' '.join(cmd_parts)
            print(f"🔄 تم تحويل '{main_cmd}' إلى '{original_command}'")

            ctx = await bot.get_context(message)
            if ctx.command:
                await bot.invoke(ctx)
                return

        await bot.process_commands(message)    # ========== الأوامر والاختصارات ==========
    if guild_id not in aliases_cache:
        await load_aliases(guild_id)

    content = message.content.strip()
    if content.startswith("!"):
        cmd_parts = content.split()
        main_cmd = cmd_parts[0][1:].lower()  # شيل ! من الأول

        original_command = aliases_cache.get(guild_id, {}).get(main_cmd)

        if original_command:
            cmd_parts[0] = '!' + original_command
            message.content = ' '.join(cmd_parts)
            print(f"🔄 تم تحويل '{main_cmd}' إلى '{original_command}'")

            ctx = await bot.get_context(message)
            if ctx.command:
                await bot.invoke(ctx)
                return

        await bot.process_commands(message)
    # ========== باقي الأوامر ==========
    if guild_id not in aliases_cache:
        await load_aliases(guild_id)

    content = message.content.strip()
    cmd_parts = content.split()
    main_cmd = cmd_parts[0].lower()

    original_command = aliases_cache.get(guild_id, {}).get(main_cmd)

    if original_command:
        cmd_parts[0] = original_command
        message.content = '!' + ' '.join(cmd_parts)
        print(f"🔄 تم تحويل '{main_cmd}' إلى '{original_command}'")

        ctx = await bot.get_context(message)
        if ctx.command:
            await bot.invoke(ctx)
            return

    if message.content.startswith("!"):
        await bot.process_commands(message)
    # ========== باقي الأوامر ==========
    if guild_id not in aliases_cache:
        await load_aliases(guild_id)

    content = message.content.strip()
    cmd_parts = content.split()
    main_cmd = cmd_parts[0].lower()

    original_command = aliases_cache.get(guild_id, {}).get(main_cmd)

    if original_command:
        cmd_parts[0] = original_command
        message.content = '!' + ' '.join(cmd_parts)
        print(f"🔄 تم تحويل '{main_cmd}' إلى '{original_command}'")

        ctx = await bot.get_context(message)
        if ctx.command:
            await bot.invoke(ctx)
            return

    if message.content.startswith("!"):
        await bot.process_commands(message)
@bot.command(name="ping")
async def ping(ctx):
	await ctx.send(f"🏓 Pong! {round(bot.latency * 1000)}ms")

#@commands.is_owner()
#async def sync_commands(ctx):
    # كود قديم@bot.command(name="sync")
#@commands.is_owner()
#async def sync_commands(ctx):
#	try:
#		synced = await bot.tree.sync()
#		await ctx.send(f"✅ تم تحديث {len(synced)} أمر")
#	except Exception as e:
#		await ctx.send(f"❌ خطأ: {e}")

@bot.command(name="server")
async def server_info(ctx):
	guild = ctx.guild
	online = len([m for m in guild.members if str(m.status) != "offline"])
	embed = discord.Embed(title=f"معلومات {guild.name}", color=discord.Color.blue())
	embed.add_field(name="🆔 المعرف", value=guild.id)
	embed.add_field(name="👥 الأعضاء", value=guild.member_count)
	embed.add_field(name="🟢 أونلاين", value=online)
	embed.add_field(name="📅 تاريخ الإنشاء", value=guild.created_at.strftime("%Y-%m-%d"))
	await ctx.send(embed=embed)

@bot.command(name="ban", aliases=['بان', 'بانكاي', 'حظر', 'باند'])
@commands.has_permissions(ban_members=True)
async def ban_command(ctx, member: discord.Member, *, reason="بدون سبب"):
	if member.top_role >= ctx.author.top_role and ctx.author != ctx.guild.owner:
		await ctx.send("❌ لا يمكنك حظر عضو برتبة أعلى من رتبتك")
		return
	try:
		await member.ban(reason=reason)
		embed = discord.Embed(title="✅ تم الحظر", description=f"**العضو:** {member.mention}\n**السبب:** {reason}", color=discord.Color.red())
		await ctx.send(embed=embed)
		log_command(str(ctx.guild.id), str(ctx.author.id), "ban", str(member.id), reason)
	except Exception as e:
		await ctx.send(f"❌ خطأ: {e}")

@bot.command(name="unban", aliases=['فك_حظر', 'مسامح'])
@commands.has_permissions(ban_members=True)
async def unban_command(ctx, *, user: str):
	user_input = user.strip('<@!>')
	try:
		user_id = int(user_input)
		user_obj = await bot.fetch_user(user_id)
	except ValueError:
		banned_users = [entry async for entry in ctx.guild.bans()]
		for ban_entry in banned_users:
			if user.lower() in ban_entry.user.name.lower():
				user_obj = ban_entry.user
				user_id = user_obj.id
				break
		else:
			await ctx.send("❌ لم يتم العثور على العضو في قائمة المحظورين")
			return

	try:
		await ctx.guild.unban(user_obj)
		embed = discord.Embed(title="✅ تم فك الحظر", description=f"**العضو:** {user_obj.name}", color=discord.Color.green())
		await ctx.send(embed=embed)
		log_command(str(ctx.guild.id), str(ctx.author.id), "unban", str(user_id))
	except Exception as e:
		await ctx.send(f"❌ خطأ: {e}")

@bot.command(name="kick", aliases=['كيك', 'طير', 'طرد'])
@commands.has_permissions(kick_members=True)
async def kick_command(ctx, member: discord.Member, *, reason="بدون سبب"):
	if member.top_role >= ctx.author.top_role and ctx.author != ctx.guild.owner:
		await ctx.send("❌ لا يمكنك طرد عضو برتبة أعلى من رتبتك")
		return
	try:
		await member.kick(reason=reason)
		await ctx.send(f"👢 تم طرد {member.mention}")
		log_command(str(ctx.guild.id), str(ctx.author.id), "kick", str(member.id), reason)
	except Exception as e:
		await ctx.send(f"❌ خطأ: {e}")

@bot.command(name="vkick", aliases=['برا'])  # شيلنا vkick من الاختصارات@commands.has_permissions(move_members=True)
async def vkick_command(ctx, member: discord.Member):
	if member.top_role >= ctx.author.top_role and ctx.author != ctx.guild.owner:
		await ctx.send("❌ لا يمكنك طرد عضو برتبة أعلى من رتبتك")
		return
	if member.voice:
		try:
			await member.move_to(None)
			await ctx.send(f"🔇 تم طرد {member.mention} من الروم الصوتي")
			log_command(str(ctx.guild.id), str(ctx.author.id), "vkick", str(member.id))
		except Exception as e:
			await ctx.send(f"❌ خطأ: {e}")
	else:
		await ctx.send("❌ العضو ليس في روم صوتي")

@bot.command(name="timeout", aliases=['تايم', 'اسكت', 'اخرس', 'اص'])
@commands.has_permissions(moderate_members=True)
async def timeout_command(ctx, member: discord.Member, duration: str, *, reason="بدون سبب"):
	if member.top_role >= ctx.author.top_role and ctx.author != ctx.guild.owner:
		await ctx.send("❌ لا يمكنك كتم عضو برتبة أعلى من رتبتك")
		return

	duration = duration.lower()
	time_seconds = 0

	try:
		if duration.endswith('s') or duration.endswith('و'):
			time_seconds = int(duration[:-1])
		elif duration.endswith('m') or duration.endswith('د'):
			time_seconds = int(duration[:-1]) * 60
		elif duration.endswith('h') or duration.endswith('س'):
			time_seconds = int(duration[:-1]) * 3600
		elif duration.endswith('d') or duration.endswith('ي'):
			time_seconds = int(duration[:-1]) * 86400
		else:
			time_seconds = int(duration) * 60
	except:
		await ctx.send("❌ صيغة المدة غير صحيحة!\nمثال: `تايم @user 10m`")
		return

	if time_seconds < 30:
		await ctx.send("❌ المدة لازم تكون أكثر من 30 ثانية")
		return
	if time_seconds > 2592000:
		await ctx.send("❌ المدة لازم تكون أقل من 30 يوم")
		return

	try:
		end_time = discord.utils.utcnow() + timedelta(seconds=time_seconds)
		await member.timeout(end_time, reason=reason)

		if time_seconds < 60:
			duration_text = f"{time_seconds} ثانية"
		elif time_seconds < 3600:
			duration_text = f"{time_seconds // 60} دقيقة"
		elif time_seconds < 86400:
			duration_text = f"{time_seconds // 3600} ساعة"
		else:
			duration_text = f"{time_seconds // 86400} يوم"

		embed = discord.Embed(title="🔇 تم كتم العضو", color=discord.Color.orange())
		embed.add_field(name="العضو", value=member.mention)
		embed.add_field(name="المدة", value=duration_text)
		embed.add_field(name="السبب", value=reason, inline=False)
		await ctx.send(embed=embed)
		log_command(str(ctx.guild.id), str(ctx.author.id), "timeout", str(member.id), f"{duration_text} - {reason}")
	except Exception as e:
		await ctx.send(f"❌ خطأ: {e}")

@bot.command(name="untimeout", aliases=['فك', 'تكلم', 'الغ_الكتم'])
@commands.has_permissions(moderate_members=True)
async def untimeout_command(ctx, member: discord.Member):
	try:
		await member.timeout(None)
		await ctx.send(f"🔊 تم فك الكتم عن {member.mention}")
		log_command(str(ctx.guild.id), str(ctx.author.id), "untimeout", str(member.id))
	except Exception as e:
		await ctx.send(f"❌ خطأ: {e}")

@bot.command(name="clear", aliases=['مسح', 'حذف', 'م'])
@commands.has_permissions(manage_messages=True)
async def clear_command(ctx, amount: int):
	try:
		await ctx.channel.purge(limit=amount + 1)
		msg = await ctx.send(f"🧹 تم مسح {amount} رسالة")
		await msg.delete(delay=3)
		log_command(str(ctx.guild.id), str(ctx.author.id), "clear", str(amount))
	except Exception as e:
		await ctx.send(f"❌ خطأ: {e}")

@bot.command(name="lock", aliases=['ق', 'قفل'])
@commands.has_permissions(manage_channels=True)
async def lock_command(ctx, channel: discord.TextChannel = None):
	channel = channel or ctx.channel
	try:
		await channel.set_permissions(ctx.guild.default_role, send_messages=False)
		embed = discord.Embed(title="🔒 تم قفل القناة", description=f"{channel.mention}", color=discord.Color.red())
		await ctx.send(embed=embed, delete_after=5)
		await ctx.message.delete()
		log_command(str(ctx.guild.id), str(ctx.author.id), "lock", channel.name)
	except Exception as e:
		await ctx.send(f"❌ خطأ: {e}")

@bot.command(name="unlock", aliases=['ف', 'فتح'])
@commands.has_permissions(manage_channels=True)
async def unlock_command(ctx, channel: discord.TextChannel = None):
	channel = channel or ctx.channel
	try:
		await channel.set_permissions(ctx.guild.default_role, send_messages=None)
		embed = discord.Embed(title="🔓 تم فتح القناة", description=f"{channel.mention}", color=discord.Color.green())
		await ctx.send(embed=embed, delete_after=5)
		await ctx.message.delete()
		log_command(str(ctx.guild.id), str(ctx.author.id), "unlock", channel.name)
	except Exception as e:
		await ctx.send(f"❌ خطأ: {e}")

@bot.command(name="role_give", aliases=['اعطاء', 'خذ', 'اعطي', 'give'])
@commands.has_permissions(manage_roles=True)
async def role_give_command(ctx, member: discord.Member, role: discord.Role):
	if role >= ctx.author.top_role and ctx.author != ctx.guild.owner:
		await ctx.send("❌ لا يمكنك إعطاء رتبة أعلى من رتبتك")
		return
	if role in member.roles:
		await ctx.send(f"❌ {member.mention} لديه هذه الرتبة بالفعل")
		return
	try:
		await member.add_roles(role)
		await ctx.send(f"✅ تم إعطاء {member.mention} رتبة {role.name}")
		log_command(str(ctx.guild.id), str(ctx.author.id), "role_give", str(member.id), role.name)
	except Exception as e:
		await ctx.send(f"❌ خطأ: {e}")

@bot.command(name="role_remove", aliases=['ازالة', 'خذ_من', 'remove'])
@commands.has_permissions(manage_roles=True)
async def role_remove_command(ctx, member: discord.Member, role: discord.Role):
	if role >= ctx.author.top_role and ctx.author != ctx.guild.owner:
		await ctx.send("❌ لا يمكنك إزالة رتبة أعلى من رتبتك")
		return
	if role not in member.roles:
		await ctx.send(f"❌ {member.mention} لا يمتلك هذه الرتبة")
		return
	try:
		await member.remove_roles(role)
		await ctx.send(f"✅ تم إزالة رتبة {role.name} من {member.mention}")
		log_command(str(ctx.guild.id), str(ctx.author.id), "role_remove", str(member.id), role.name)
	except Exception as e:
		await ctx.send(f"❌ خطأ: {e}")

@bot.command(name="warn", aliases=['ت', 'تحذير', 'ارن'])
@commands.has_permissions(moderate_members=True)
async def warn_command(ctx, member: discord.Member, *, reason="بدون سبب"):
	try:
		add_warning(str(member.id), str(ctx.guild.id), reason, str(ctx.author.id))
		embed = discord.Embed(title="⚠️ تم تحذير العضو", color=discord.Color.orange())
		embed.add_field(name="العضو", value=member.mention)
		embed.add_field(name="السبب", value=reason)
		await ctx.send(embed=embed)
		log_command(str(ctx.guild.id), str(ctx.author.id), "warn", str(member.id), reason)
	except Exception as e:
		await ctx.send(f"❌ خطأ: {e}")

@bot.command(name="warnings", aliases=['تحذيرات'])
@commands.has_permissions(moderate_members=True)
async def warnings_command(ctx, member: discord.Member):
	try:
		warnings = get_user_warnings(str(member.id), str(ctx.guild.id))
		if not warnings:
			await ctx.send(f"✅ {member.mention} لا يوجد لديه تحذيرات")
			return
		embed = discord.Embed(title=f"⚠️ تحذيرات {member.name}", color=discord.Color.orange())
		for i, w in enumerate(warnings[:5]):
			mod = ctx.guild.get_member(int(w['moderator_id']))
			mod_name = mod.name if mod else "غير معروف"
			embed.add_field(name=f"تحذير #{i+1}", value=f"السبب: {w['reason']}\nبواسطة: {mod_name}\nالتاريخ: {w['warned_at'][:10]}", inline=False)
		if len(warnings) > 5:
			embed.set_footer(text=f"و {len(warnings)-5} تحذيرات أخرى")
		await ctx.send(embed=embed)
	except Exception as e:
		await ctx.send(f"❌ خطأ: {e}")

@bot.tree.command(name="ids", description="📋 عرض جميع IDs الرتب في السيرفر")
async def show_ids(interaction: discord.Interaction):
	roles = interaction.guild.roles
	embed = discord.Embed(title="📋 قائمة IDs الرتب", color=discord.Color.blue())
	role_list = []
	for role in sorted(roles, key=lambda r: r.position, reverse=True)[:25]:
		if role.name != "@everyone":
			role_list.append(f"**{role.name}**\n`{role.id}`")
	embed.description = "\n".join(role_list) if role_list else "لا توجد رتب"
	await interaction.response.send_message(embed=embed)

@bot.tree.command(name="move", description="🔊 نقل عضو من روم صوتي لآخر")
@app_commands.default_permissions(move_members=True)
@app_commands.describe(member="العضو", channel="الروم الصوتي المستهدف")
async def move_slash(interaction: discord.Interaction, member: discord.Member, channel: discord.VoiceChannel):
	if member.top_role >= interaction.user.top_role and interaction.user != interaction.guild.owner:
		await interaction.response.send_message("❌ لا يمكنك نقل عضو برتبة أعلى من رتبتك", ephemeral=True)
		return
	if not member.voice:
		await interaction.response.send_message("❌ العضو ليس في روم صوتي", ephemeral=True)
		return
	try:
		await member.move_to(channel)
		embed = discord.Embed(title="🔊 تم نقل العضو", color=discord.Color.blue())
		embed.add_field(name="العضو", value=member.mention)
		embed.add_field(name="إلى", value=channel.mention)
		await interaction.response.send_message(embed=embed)
		log_command(str(interaction.guild.id), str(interaction.user.id), "move", str(member.id), channel.name)
	except Exception as e:
		await interaction.response.send_message(f"❌ خطأ: {e}", ephemeral=True)

@bot.tree.command(name="move_me", description="🔊 نقل نفسك لروم صوتي آخر")
@app_commands.describe(channel="الروم الصوتي المستهدف")
async def move_me_slash(interaction: discord.Interaction, channel: discord.VoiceChannel):
	if not interaction.user.voice:
		await interaction.response.send_message("❌ أنت لست في روم صوتي", ephemeral=True)
		return
	try:
		await interaction.user.move_to(channel)
		await interaction.response.send_message(f"✅ تم نقلك إلى {channel.mention}", ephemeral=True)
		log_command(str(interaction.guild.id), str(interaction.user.id), "move_me", str(interaction.user.id), channel.name)
	except Exception as e:
		await interaction.response.send_message(f"❌ خطأ: {e}", ephemeral=True)

@bot.tree.command(name="move_all", description="🔊 نقل كل الأعضاء من روم لآخر")
@app_commands.default_permissions(move_members=True)
@app_commands.describe(from_channel="الروم المصدر", to_channel="الروم المستهدف")
async def move_all_slash(interaction: discord.Interaction, from_channel: discord.VoiceChannel, to_channel: discord.VoiceChannel):
	if not from_channel.members:
		await interaction.response.send_message("❌ لا يوجد أعضاء في هذا الروم", ephemeral=True)
		return
	count = 0
	for member in from_channel.members:
		if member.top_role < interaction.user.top_role or interaction.user == interaction.guild.owner:
			try:
				await member.move_to(to_channel)
				count += 1
			except:
				pass
	embed = discord.Embed(title="🔊 تم نقل الأعضاء", color=discord.Color.blue())
	embed.add_field(name="من", value=from_channel.mention)
	embed.add_field(name="إلى", value=to_channel.mention)
	embed.add_field(name="العدد", value=str(count))
	await interaction.response.send_message(embed=embed)
	log_command(str(interaction.guild.id), str(interaction.user.id), "move_all", str(count))

@bot.tree.command(name="panel_1", description="🎫 إرسال لوحة التذاكر 1")
async def panel_1(interaction: discord.Interaction):
	await send_ticket_panel(interaction, 1)

@bot.tree.command(name="panel_2", description="🎫 إرسال لوحة التذاكر 2")
async def panel_2(interaction: discord.Interaction):
	await send_ticket_panel(interaction, 2)

@bot.tree.command(name="panel_3", description="🎫 إرسال لوحة التذاكر 3")
async def panel_3(interaction: discord.Interaction):
	await send_ticket_panel(interaction, 3)

@bot.tree.command(name="ban", description="🚫 حظر عضو من السيرفر")
@app_commands.default_permissions(ban_members=True)
@app_commands.describe(member="العضو", reason="السبب")
async def ban_slash(interaction: discord.Interaction, member: discord.Member, reason: str = "بدون سبب"):
	if member.top_role >= interaction.user.top_role and interaction.user != interaction.guild.owner:
		await interaction.response.send_message("❌ لا يمكنك حظر عضو برتبة أعلى من رتبتك", ephemeral=True)
		return
	try:
		await member.ban(reason=reason)
		await interaction.response.send_message(f"✅ تم حظر {member.mention}", ephemeral=True)
		log_command(str(interaction.guild.id), str(interaction.user.id), "ban", str(member.id), reason)
	except Exception as e:
		await interaction.response.send_message(f"❌ خطأ: {e}", ephemeral=True)

@bot.tree.command(name="kick", description="👢 طرد عضو من السيرفر")
@app_commands.default_permissions(kick_members=True)
@app_commands.describe(member="العضو", reason="السبب")
async def kick_slash(interaction: discord.Interaction, member: discord.Member, reason: str = "بدون سبب"):
	if member.top_role >= interaction.user.top_role and interaction.user != interaction.guild.owner:
		await interaction.response.send_message("❌ لا يمكنك طرد عضو برتبة أعلى من رتبتك", ephemeral=True)
		return
	try:
		await member.kick(reason=reason)
		await interaction.response.send_message(f"✅ تم طرد {member.mention}", ephemeral=True)
		log_command(str(interaction.guild.id), str(interaction.user.id), "kick", str(member.id), reason)
	except Exception as e:
		await interaction.response.send_message(f"❌ خطأ: {e}", ephemeral=True)

@bot.tree.command(name="timeout", description="⏱️ كتم مؤقت للعضو")
@app_commands.default_permissions(moderate_members=True)
@app_commands.describe(member="العضو", minutes="عدد الدقائق", reason="السبب")
async def timeout_slash(interaction: discord.Interaction, member: discord.Member, minutes: int = 10, reason: str = "بدون سبب"):
	if member.top_role >= interaction.user.top_role and interaction.user != interaction.guild.owner:
		await interaction.response.send_message("❌ لا يمكنك كتم عضو برتبة أعلى من رتبتك", ephemeral=True)
		return
	try:
		duration = discord.utils.utcnow() + timedelta(minutes=minutes)
		await member.timeout(duration, reason=reason)
		await interaction.response.send_message(f"✅ تم كتم {member.mention} لمدة {minutes} دقيقة", ephemeral=True)
		log_command(str(interaction.guild.id), str(interaction.user.id), "timeout", str(member.id), reason)
	except Exception as e:
		await interaction.response.send_message(f"❌ خطأ: {e}", ephemeral=True)
@bot.tree.command(name="untimeout", description="🔊 فك الكتم عن العضو")
@app_commands.default_permissions(moderate_members=True)
@app_commands.describe(member="العضو")
async def untimeout_slash(interaction: discord.Interaction, member: discord.Member):
	try:
		await member.timeout(None)
		await interaction.response.send_message(f"✅ تم فك الكتم عن {member.mention}", ephemeral=True)
		log_command(str(interaction.guild.id), str(interaction.user.id), "untimeout", str(member.id))
	except Exception as e:
		await interaction.response.send_message(f"❌ خطأ: {e}", ephemeral=True)

@bot.tree.command(name="warn", description="⚠️ تحذير عضو")
@app_commands.default_permissions(moderate_members=True)
@app_commands.describe(member="العضو", reason="السبب")
async def warn_slash(interaction: discord.Interaction, member: discord.Member, reason: str = "بدون سبب"):
	try:
		add_warning(str(member.id), str(interaction.guild.id), reason, str(interaction.user.id))
		await interaction.response.send_message(f"⚠️ تم تحذير {member.mention}", ephemeral=True)
		log_command(str(interaction.guild.id), str(interaction.user.id), "warn", str(member.id), reason)
	except Exception as e:
		await interaction.response.send_message(f"❌ خطأ: {e}", ephemeral=True)

@bot.tree.command(name="warnings", description="📋 عرض تحذيرات العضو")
@app_commands.default_permissions(moderate_members=True)
@app_commands.describe(member="العضو")
async def warnings_slash(interaction: discord.Interaction, member: discord.Member):
	try:
		warnings = get_user_warnings(str(member.id), str(interaction.guild.id))
		if not warnings:
			await interaction.response.send_message(f"✅ {member.mention} لا يوجد لديه تحذيرات", ephemeral=True)
			return
		embed = discord.Embed(title=f"⚠️ تحذيرات {member.name}", color=discord.Color.orange())
		for i, w in enumerate(warnings[:5]):
			mod = interaction.guild.get_member(int(w['moderator_id']))
			mod_name = mod.name if mod else "غير معروف"
			embed.add_field(name=f"تحذير #{i+1}", value=f"السبب: {w['reason']}\nبواسطة: {mod_name}\nالتاريخ: {w['warned_at'][:10]}", inline=False)
		await interaction.response.send_message(embed=embed, ephemeral=True)
	except Exception as e:
		await interaction.response.send_message(f"❌ خطأ: {e}", ephemeral=True)

@bot.tree.command(name="mute", description="🔇 كتم العضو في الشات")
@app_commands.default_permissions(moderate_members=True)
@app_commands.describe(member="العضو")
async def mute_slash(interaction: discord.Interaction, member: discord.Member):
	if member.top_role >= interaction.user.top_role and interaction.user != interaction.guild.owner:
		await interaction.response.send_message("❌ لا يمكنك كتم عضو برتبة أعلى من رتبتك", ephemeral=True)
		return
	try:
		await member.edit(communication_disabled_until=discord.utils.utcnow() + timedelta(days=365))
		await interaction.response.send_message(f"🔇 تم كتم {member.mention}", ephemeral=True)
		log_command(str(interaction.guild.id), str(interaction.user.id), "mute", str(member.id))
	except Exception as e:
		await interaction.response.send_message(f"❌ خطأ: {e}", ephemeral=True)

@bot.tree.command(name="unmute", description="🔊 فك الكتم عن العضو")
@app_commands.default_permissions(moderate_members=True)
@app_commands.describe(member="العضو")
async def unmute_slash(interaction: discord.Interaction, member: discord.Member):
	try:
		await member.edit(communication_disabled_until=None)
		await interaction.response.send_message(f"🔊 تم فك الكتم عن {member.mention}", ephemeral=True)
		log_command(str(interaction.guild.id), str(interaction.user.id), "unmute", str(member.id))
	except Exception as e:
		await interaction.response.send_message(f"❌ خطأ: {e}", ephemeral=True)

@bot.tree.command(name="vkick", description="🔇 طرد عضو من الروم الصوتي")
@app_commands.default_permissions(move_members=True)
@app_commands.describe(member="العضو")
async def vkick_slash(interaction: discord.Interaction, member: discord.Member):
	if member.top_role >= interaction.user.top_role and interaction.user != interaction.guild.owner:
		await interaction.response.send_message("❌ لا يمكنك طرد عضو برتبة أعلى من رتبتك", ephemeral=True)
		return
	if member.voice:
		try:
			await member.move_to(None)
			await interaction.response.send_message(f"🔇 تم طرد {member.mention} من الروم الصوتي", ephemeral=True)
			log_command(str(interaction.guild.id), str(interaction.user.id), "vkick", str(member.id))
		except Exception as e:
			await interaction.response.send_message(f"❌ خطأ: {e}", ephemeral=True)
	else:
		await interaction.response.send_message("❌ العضو ليس في روم صوتي", ephemeral=True)

@bot.tree.command(name="nick", description="✏️ تغيير اسم العضو")
@app_commands.default_permissions(manage_nicknames=True)
@app_commands.describe(member="العضو", nickname="الاسم الجديد")
async def nick_slash(interaction: discord.Interaction, member: discord.Member, nickname: str):
	if member.top_role >= interaction.user.top_role and interaction.user != interaction.guild.owner:
		await interaction.response.send_message("❌ لا يمكنك تغيير اسم عضو برتبة أعلى من رتبتك", ephemeral=True)
		return
	try:
		await member.edit(nick=nickname)
		await interaction.response.send_message(f"✏️ تم تغيير اسم {member.mention} إلى {nickname}", ephemeral=True)
		log_command(str(interaction.guild.id), str(interaction.user.id), "nick", str(member.id), nickname)
	except Exception as e:
		await interaction.response.send_message(f"❌ خطأ: {e}", ephemeral=True)

@bot.tree.command(name="lock", description="🔒 قفل القناة")
@app_commands.default_permissions(manage_channels=True)
@app_commands.describe(channel="القناة (اختياري)")
async def lock_slash(interaction: discord.Interaction, channel: discord.TextChannel = None):
	channel = channel or interaction.channel
	try:
		await channel.set_permissions(interaction.guild.default_role, send_messages=False)
		await interaction.response.send_message(f"🔒 تم قفل {channel.mention}", ephemeral=True)
		log_command(str(interaction.guild.id), str(interaction.user.id), "lock", channel.name)
	except Exception as e:
		await interaction.response.send_message(f"❌ خطأ: {e}", ephemeral=True)

@bot.tree.command(name="unlock", description="🔓 فتح القناة")
@app_commands.default_permissions(manage_channels=True)
@app_commands.describe(channel="القناة (اختياري)")
async def unlock_slash(interaction: discord.Interaction, channel: discord.TextChannel = None):
	channel = channel or interaction.channel
	try:
		await channel.set_permissions(interaction.guild.default_role, send_messages=None)
		await interaction.response.send_message(f"🔓 تم فتح {channel.mention}", ephemeral=True)
		log_command(str(interaction.guild.id), str(interaction.user.id), "unlock", channel.name)
	except Exception as e:
		await interaction.response.send_message(f"❌ خطأ: {e}", ephemeral=True)

@bot.tree.command(name="role_give", description="➕ إضافة رتبة لعضو")
@app_commands.default_permissions(manage_roles=True)
@app_commands.describe(member="العضو", role="الرتبة")
async def role_give_slash(interaction: discord.Interaction, member: discord.Member, role: discord.Role):
	if role >= interaction.user.top_role and interaction.user != interaction.guild.owner:
		await interaction.response.send_message("❌ لا يمكنك إعطاء رتبة أعلى من رتبتك", ephemeral=True)
		return
	if role in member.roles:
		await interaction.response.send_message(f"❌ {member.mention} لديه هذه الرتبة بالفعل", ephemeral=True)
		return
	try:
		await member.add_roles(role)
		await interaction.response.send_message(f"✅ تم إعطاء {member.mention} رتبة {role.name}", ephemeral=True)
		log_command(str(interaction.guild.id), str(interaction.user.id), "role_give", str(member.id), role.name)
	except Exception as e:
		await interaction.response.send_message(f"❌ خطأ: {e}", ephemeral=True)

@bot.tree.command(name="role_remove", description="➖ إزالة رتبة من عضو")
@app_commands.default_permissions(manage_roles=True)
@app_commands.describe(member="العضو", role="الرتبة")
async def role_remove_slash(interaction: discord.Interaction, member: discord.Member, role: discord.Role):
	if role >= interaction.user.top_role and interaction.user != interaction.guild.owner:
		await interaction.response.send_message("❌ لا يمكنك إزالة رتبة أعلى من رتبتك", ephemeral=True)
		return
	if role not in member.roles:
		await interaction.response.send_message(f"❌ {member.mention} لا يمتلك هذه الرتبة", ephemeral=True)
		return
	try:
		await member.remove_roles(role)
		await interaction.response.send_message(f"✅ تم إزالة رتبة {role.name} من {member.mention}", ephemeral=True)
		log_command(str(interaction.guild.id), str(interaction.user.id), "role_remove", str(member.id), role.name)
	except Exception as e:
		await interaction.response.send_message(f"❌ خطأ: {e}", ephemeral=True)

# ========== دوال التذاكر ==========
async def send_ticket_panel(interaction: discord.Interaction, panel_number: int):
	panels = get_server_ticket_panels(str(interaction.guild.id))

	if not panels or len(panels) < panel_number:
		await interaction.response.send_message(f"❌ البانل رقم {panel_number} غير موجود", ephemeral=True)
		return

	panel = panels[panel_number - 1]

	await interaction.response.defer(ephemeral=True)

	if panel['message_type'] == 'embed':
		embed = discord.Embed(
			title=panel['embed_title'] or f"لوحة التذاكر {panel_number}",
			description=panel['embed_description'] or "اختر أحد الخيارات أدناه",
			color=int(panel['embed_color'].replace('#', ''), 16) if panel['embed_color'] else 0x5865F2
		)
		if panel.get('image_url'):
			embed.set_image(url=panel['image_url'])
		if panel.get('thumbnail_url'):
			embed.set_thumbnail(url=panel['thumbnail_url'])

		if panel['interaction_type'] == 'buttons':
			view = TicketButtonsView(panel['options'], panel, interaction.guild.id)
			await interaction.channel.send(embed=embed, view=view)
		else:
			view = TicketMenuView(panel['options'], panel, interaction.guild.id)
			await interaction.channel.send(embed=embed, view=view)
	else:
		content = panel['content'] or f"**لوحة التذاكر {panel_number}**\nاضغط على الزر أدناه لفتح تذكرة"

		if panel['interaction_type'] == 'buttons':
			view = TicketButtonsView(panel['options'], panel, interaction.guild.id)
			await interaction.channel.send(content=content, view=view)
		else:
			view = TicketMenuView(panel['options'], panel, interaction.guild.id)
			await interaction.channel.send(content=content, view=view)

	await interaction.followup.send(f"✅ تم إرسال البانل رقم {panel_number} بنجاح!", ephemeral=True)

class TicketButtonsView(discord.ui.View):
	def __init__(self, options, panel, guild_id):
		super().__init__(timeout=None)
		self.panel = panel
		self.guild_id = guild_id

		for i, opt in enumerate(options):
			style_map = {
				'green': discord.ButtonStyle.success,
				'red': discord.ButtonStyle.danger,
				'blue': discord.ButtonStyle.primary,
				'grey': discord.ButtonStyle.secondary
			}
			style = style_map.get(opt.get('color', 'blue'), discord.ButtonStyle.primary)

			button_label = opt.get('label', f'زر {i+1}')
			button = discord.ui.Button(
				style=style,
				label=button_label,
				emoji=opt.get('emoji') or None,
				custom_id=f"ticket_btn_{button_label[:20]}"
			)
			button.callback = self.create_ticket_callback(opt)
			self.add_item(button)

	def create_ticket_callback(self, option):
		async def callback(interaction: discord.Interaction):
			await create_ticket_channel(interaction, option, self.panel, self.guild_id)
		return callback

class TicketMenuView(discord.ui.View):
	def __init__(self, options, panel, guild_id):
		super().__init__(timeout=None)
		self.panel = panel
		self.guild_id = guild_id

		select_options = []
		for i, opt in enumerate(options):
			option_label = opt.get('label', f'خيار {i+1}')
			select_options.append(
				discord.SelectOption(
					label=option_label,
					value=option_label,
					description=opt.get('description', ''),
					emoji=opt.get('emoji') or None
				)
			)

		menu_placeholder = panel.get('menu_placeholder', 'اختر خياراً...')

		select = discord.ui.Select(
			placeholder=menu_placeholder,
			options=select_options,
			custom_id="ticket_menu"
		)
		select.callback = self.select_callback
		self.add_item(select)

	async def select_callback(self, interaction: discord.Interaction):
		selected_value = interaction.data['values'][0]
		selected_option = next((opt for opt in self.panel['options'] if opt.get('label') == selected_value), None)
		await create_ticket_channel(interaction, selected_option, self.panel, self.guild_id)

async def create_ticket_channel(interaction: discord.Interaction, option, panel, guild_id: str):
	if option is None:
		option = {'label': 'استفسار', 'description': '', 'emoji': ''}

	guild = interaction.guild
	user = interaction.user
	server_id = str(guild.id)

	existing_tickets = get_user_tickets(server_id, str(user.id))
	if existing_tickets:
		channels = []
		for ticket in existing_tickets:
			channel = guild.get_channel(int(ticket['channel_id']))
			if channel:
				channels.append(channel.mention)

		if channels:
			await interaction.response.send_message(
				f"❌ لديك بالفعل تذكرة مفتوحة: {', '.join(channels)}\n"
				"يرجى إغلاق التذكرة الحالية قبل فتح تذكرة جديدة.",
				ephemeral=True
			)
			return

	ticket_settings = get_server_ticket_settings(server_id)
	ticket_number = get_next_ticket_number(server_id)
	channel_name = f"🎫・{str(ticket_number).zfill(2)}"

	support_role_ids = ticket_settings.get('support_roles', []) if ticket_settings else []
	admin_role_ids = ticket_settings.get('admin_roles', []) if ticket_settings else []
	all_staff_roles = support_role_ids + admin_role_ids

	support_mentions = []
	admin_mentions = []

	overwrites = {
		guild.default_role: discord.PermissionOverwrite(read_messages=False),
		user: discord.PermissionOverwrite(read_messages=True, send_messages=True, attach_files=True),
		guild.me: discord.PermissionOverwrite(read_messages=True, send_messages=True, manage_channels=True)
	}

	for role_id in admin_role_ids:
		try:
			role = guild.get_role(int(role_id))
			if role:
				overwrites[role] = discord.PermissionOverwrite(read_messages=True, send_messages=True)
				admin_mentions.append(role.mention)
		except:
			pass

	for role_id in support_role_ids:
		try:
			role = guild.get_role(int(role_id))
			if role:
				overwrites[role] = discord.PermissionOverwrite(read_messages=True, send_messages=False)
				support_mentions.append(role.mention)
		except:
			pass

	try:
		channel = await guild.create_text_channel(
			name=channel_name,
			overwrites=overwrites,
			topic=f"Ticket by {user.name} | {option.get('label', 'استفسار')}"
		)

		create_ticket(
			server_id=server_id,
			ticket_number=ticket_number,
			channel_id=str(channel.id),
			user_id=str(user.id),
			user_name=user.name,
			category=option.get('label', 'استفسار')
		)

		welcome_title = ticket_settings.get('welcome_title', '🎫 تم فتح تذكرة جديدة') if ticket_settings else '🎫 تم فتح تذكرة جديدة'
		welcome_description = ticket_settings.get('welcome_description', 'مرحباً بك! سيتم الرد عليك في أقرب وقت') if ticket_settings else 'مرحباً بك! سيتم الرد عليك في أقرب وقت'
		welcome_color = ticket_settings.get('welcome_color', '#FF0000') if ticket_settings else '#FF0000'

		embed = discord.Embed(
			title=welcome_title,
			description=f"{welcome_description}",
			color=int(welcome_color.replace('#', ''), 16)
		)

		embed.add_field(name="**[👤] : مالك التذكرة**", value=user.mention, inline=True)

		if admin_mentions:
			embed.add_field(name="**[👑] : مسؤولي التذاكر**", value=", ".join(admin_mentions), inline=True)
		if support_mentions:
			embed.add_field(name="**[🛡️] : عاملي التذاكر**", value=", ".join(support_mentions), inline=True)

		current_time = datetime.now().strftime("%A, %B %d, %Y %I:%M %p")
		embed.add_field(name="**[📆] : تاريخ التذكرة**", value=f"**{current_time}**", inline=True)
		embed.add_field(name="**[🔢] : رقم التذكرة**", value=f"```{ticket_number}```", inline=True)
		embed.add_field(name="**[❔] : قسم التذكرة**", value=f"```{option.get('label', 'استفسار')}```", inline=True)

		if option.get('description'):
			embed.add_field(name="📝 تفاصيل", value=option.get('description'), inline=False)

		if panel.get('image_url'):
			embed.set_image(url=panel['image_url'])

		embed.set_footer(text=f"ID: {ticket_number}")

		view = TicketControlView(
			server_id,
			str(user.id),
			support_role_ids,
			admin_role_ids,
			all_staff_roles,
			ticket_settings
		)

		mentions = " ".join(admin_mentions) if admin_mentions else ""
		await channel.send(
			content=f"{user.mention} {mentions}",
			embed=embed,
			view=view
		)

		await interaction.response.send_message(f"✅ تم إنشاء تذكرتك: {channel.mention}", ephemeral=True)

	except Exception as e:
		print(f"❌ Error creating ticket: {e}")
		await interaction.response.send_message("❌ حدث خطأ في إنشاء التذكرة.", ephemeral=True)

class TicketControlView(discord.ui.View):
	def __init__(self, server_id: str, user_id: str, support_role_ids: list, admin_role_ids: list, all_staff_roles: list, ticket_settings: dict):
		super().__init__(timeout=None)
		self.server_id = server_id
		self.user_id = user_id
		self.support_role_ids = support_role_ids
		self.admin_role_ids = admin_role_ids
		self.all_staff_roles = all_staff_roles
		self.claimed_by = None

		claim_color_map = {
			'blue': discord.ButtonStyle.primary,
			'green': discord.ButtonStyle.success,
			'red': discord.ButtonStyle.danger,
			'grey': discord.ButtonStyle.secondary
		}
		claim_color = claim_color_map.get(ticket_settings.get('claim_button_color', 'blue') if ticket_settings else 'blue', discord.ButtonStyle.primary)
		claim_emoji = ticket_settings.get('claim_button_emoji', '📥') if ticket_settings else '📥'

		self.claim_button = discord.ui.Button(
			style=claim_color,
			label="استلام التذكرة",
			emoji=claim_emoji,
			custom_id="ticket_claim"
		)
		self.claim_button.callback = self.claim_callback
		self.add_item(self.claim_button)

		manage_color_map = {
			'blue': discord.ButtonStyle.primary,
			'green': discord.ButtonStyle.success,
			'red': discord.ButtonStyle.danger,
			'grey': discord.ButtonStyle.secondary
		}
		manage_color = manage_color_map.get(ticket_settings.get('manage_button_color', 'grey') if ticket_settings else 'grey', discord.ButtonStyle.secondary)
		manage_emoji = ticket_settings.get('manage_button_emoji', '⚙️') if ticket_settings else '⚙️'

		self.manage_button = discord.ui.Button(
			style=manage_color,
			label="إدارة التذكرة",
			emoji=manage_emoji,
			custom_id="ticket_manage"
		)
		self.manage_button.callback = self.manage_callback
		self.add_item(self.manage_button)

	async def claim_callback(self, interaction: discord.Interaction):
		user_roles = [str(role.id) for role in interaction.user.roles]

		is_admin = any(role_id in self.admin_role_ids for role_id in user_roles)
		is_support = any(role_id in self.support_role_ids for role_id in user_roles)

		if not (is_admin or is_support):
			await interaction.response.send_message("❌ ليس لديك صلاحية لاستلام التذاكر.", ephemeral=True)
			return

		channel = interaction.channel
		ticket = get_ticket_by_channel(str(channel.id))

		if not ticket:
			await interaction.response.send_message("❌ هذه ليست تذكرة صالحة.", ephemeral=True)
			return

		if ticket.get('claimed_by'):
			if ticket['claimed_by'] == str(interaction.user.id):
				await interaction.response.send_message("✅ أنت بالفعل مستلم هذه التذكرة.", ephemeral=True)
			else:
				claimed_user = interaction.guild.get_member(int(ticket['claimed_by']))
				claimed_name = claimed_user.mention if claimed_user else "شخص آخر"
				await interaction.response.send_message(f"❌ هذه التذكرة مستلمة بالفعل بواسطة {claimed_name}", ephemeral=True)
			return

		if is_support and not is_admin:
			await channel.set_permissions(interaction.user, read_messages=True, send_messages=True)

		claim_ticket(str(channel.id), str(interaction.user.id))
		self.claimed_by = str(interaction.user.id)

		claim_embed = discord.Embed(
			title="📥 **Claim Ticket**",
			description=f"✅ **تم استلام التذكرة بواسطة:** {interaction.user.mention}",
			color=discord.Color.green()
		)

		current_time = datetime.now().strftime("%Y-%m-%d %I:%M %p")
		claim_embed.add_field(
			name="⏰ وقت الاستلام",
			value=f"```{current_time}```",
			inline=False
		)

		claim_embed.set_footer(text=f"Ticket #{ticket.get('ticket_number', 'N/A')}")

		await channel.send(embed=claim_embed)

		await interaction.response.send_message(f"📥 تم استلام التذكرة بنجاح!", ephemeral=True)

	async def check_permission(self, interaction: discord.Interaction):
		user_roles = [str(role.id) for role in interaction.user.roles]

		if any(role_id in self.admin_role_ids for role_id in user_roles):
			return True

		if any(role_id in self.support_role_ids for role_id in user_roles):
			ticket = get_ticket_by_channel(str(interaction.channel.id))
			if ticket and ticket.get('claimed_by') == str(interaction.user.id):
				return True
			return False

		return False

	async def manage_callback(self, interaction: discord.Interaction):
		if not await self.check_permission(interaction):
			await interaction.response.send_message("❌ ليس لديك صلاحية لإدارة هذه التذكرة.", ephemeral=True)
			return

		view = TicketManagementView(self.server_id, self.user_id, self.support_role_ids, self.admin_role_ids, self.all_staff_roles)

		embed = discord.Embed(
			title="⚙️ إدارة التذكرة",
			description="اختر الإجراء المناسب من القائمة أدناه",
			color=discord.Color.blue()
		)

		await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

class TicketManagementView(discord.ui.View):
	def __init__(self, server_id: str, user_id: str, support_role_ids: list, admin_role_ids: list, all_staff_roles: list):
		super().__init__(timeout=60)
		self.server_id = server_id
		self.user_id = user_id
		self.support_role_ids = support_role_ids
		self.admin_role_ids = admin_role_ids
		self.all_staff_roles = all_staff_roles

		select = discord.ui.Select(
			placeholder="اختر خياراً للتذكرة...",
			options=[
				discord.SelectOption(label="إلغاء الاستلام", description="إلغاء استلام التذكرة", emoji="🔄", value="unclaim"),
				discord.SelectOption(label="إغلاق بسبب", description="إغلاق التذكرة بسبب", emoji="🔒", value="close_with_reason"),
				discord.SelectOption(label="إضافة شخص للتذكرة", description="إضافة شخص إلى التذكرة", emoji="👤", value="add_member"),
				discord.SelectOption(label="إزالة شخص من التذكرة", description="إزالة شخص من التذكرة", emoji="🚫", value="remove_member"),
				discord.SelectOption(label="تذكير عبر الرسائل", description="إرسال تذكير للعضو", emoji="💬", value="dm_reminder")
			]
		)
		select.callback = self.management_callback
		self.add_item(select)

	async def management_callback(self, interaction: discord.Interaction):
		selected = interaction.data['values'][0]
		channel = interaction.channel

		if selected == "unclaim":
			await self.handle_unclaim(interaction, channel)
		elif selected == "close_with_reason":
			await interaction.response.send_modal(CloseWithReasonModal(self.server_id, self.user_id, self.admin_role_ids, self.support_role_ids))
		elif selected == "add_member":
			await interaction.response.send_modal(AddMemberModal(self.server_id, self.user_id, self.admin_role_ids))
		elif selected == "remove_member":
			await interaction.response.send_modal(RemoveMemberModal(self.server_id, self.user_id, self.admin_role_ids))
		elif selected == "dm_reminder":
			await self.handle_dm_reminder(interaction, channel)

	async def handle_unclaim(self, interaction: discord.Interaction, channel):
		user_roles = [str(role.id) for role in interaction.user.roles]

		is_admin = any(role_id in self.admin_role_ids for role_id in user_roles)
		ticket = get_ticket_by_channel(str(channel.id))

		if not is_admin and ticket.get('claimed_by') != str(interaction.user.id):
			await interaction.response.send_message("❌ ليس لديك صلاحية لإلغاء استلام هذه التذكرة.", ephemeral=True)
			return

		unclaim_ticket(str(channel.id))

		if not is_admin:
			await channel.set_permissions(interaction.user, read_messages=True, send_messages=False)

		await interaction.response.send_message(f"🔄 تم إلغاء استلام التذكرة بواسطة {interaction.user.mention}")

	async def handle_dm_reminder(self, interaction: discord.Interaction, channel):
		try:
			member = interaction.guild.get_member(int(self.user_id))
			if member:
				embed = discord.Embed(
					title="⏰ تذكير بالتذكرة",
					description=f"لديك تذكرة مفتوحة في سيرفر **{interaction.guild.name}**\n"
								f"رابط التذكرة: {channel.mention}",
					color=discord.Color.blue()
				)
				await member.send(embed=embed)
				await interaction.response.send_message(f"💬 تم إرسال تذكير إلى <@{self.user_id}>", ephemeral=False)
			else:
				await interaction.response.send_message("❌ لم يتم العثور على العضو", ephemeral=True)
		except:
			await interaction.response.send_message("❌ فشل إرسال الرسالة الخاصة", ephemeral=True)

class CloseWithReasonModal(discord.ui.Modal, title="إغلاق التذكرة"):
	def __init__(self, server_id: str, user_id: str, admin_role_ids: list, support_role_ids: list):
		super().__init__()
		self.server_id = server_id
		self.user_id = user_id
		self.admin_role_ids = admin_role_ids
		self.support_role_ids = support_role_ids

	reason = discord.ui.TextInput(
		label="سبب الإغلاق",
		placeholder="اكتب سبب إغلاق التذكرة هنا...",
		required=True,
		style=discord.TextStyle.paragraph,
		max_length=300
	)

	async def on_submit(self, interaction: discord.Interaction):
		channel = interaction.channel
		user_roles = [str(role.id) for role in interaction.user.roles]

		is_admin = any(role_id in self.admin_role_ids for role_id in user_roles)
		ticket = get_ticket_by_channel(str(channel.id))

		if not is_admin and ticket.get('claimed_by') != str(interaction.user.id) and str(interaction.user.id) != self.user_id:
			await interaction.response.send_message("❌ ليس لديك صلاحية لإغلاق هذه التذكرة.", ephemeral=True)
			return

		embed = discord.Embed(
			title="🔒 تم إغلاق التذكرة",
			description=f"**السبب:** {self.reason.value}",
			color=discord.Color.red()
		)
		embed.set_footer(text=f"تم الإغلاق بواسطة {interaction.user.name}")

		await interaction.response.send_message(embed=embed)

		await asyncio.sleep(5)
		close_ticket(str(channel.id), str(interaction.user.id))
		await channel.delete()

class AddMemberModal(discord.ui.Modal, title="إضافة شخص للتذكرة"):
	def __init__(self, server_id: str, user_id: str, admin_role_ids: list):
		super().__init__()
		self.server_id = server_id
		self.user_id = user_id
		self.admin_role_ids = admin_role_ids

	member_id = discord.ui.TextInput(
		label="ID العضو",
		placeholder="أدخل ID العضو الذي تريد إضافته",
		required=True,
		min_length=17,
		max_length=20
	)

	async def on_submit(self, interaction: discord.Interaction):
		user_roles = [str(role.id) for role in interaction.user.roles]
		if not any(role_id in self.admin_role_ids for role_id in user_roles):
			await interaction.response.send_message("❌ فقط مسؤولي التذاكر يمكنهم إضافة أشخاص.", ephemeral=True)
			return

		try:
			member_id = int(self.member_id.value)
			guild = interaction.guild
			member = guild.get_member(member_id)

			if not member:
				await interaction.response.send_message("❌ لم يتم العثور على العضو بهذا ID", ephemeral=True)
				return

			channel = interaction.channel
			await channel.set_permissions(member, read_messages=True, send_messages=True)

			await interaction.response.send_message(f"✅ تم إضافة {member.mention} إلى التذكرة")

		except ValueError:
			await interaction.response.send_message("❌ ID العضو غير صالح", ephemeral=True)

class RemoveMemberModal(discord.ui.Modal, title="إزالة شخص من التذكرة"):
	def __init__(self, server_id: str, user_id: str, admin_role_ids: list):
		super().__init__()
		self.server_id = server_id
		self.user_id = user_id
		self.admin_role_ids = admin_role_ids

	member_id = discord.ui.TextInput(
		label="ID العضو",
		placeholder="أدخل ID العضو الذي تريد إزالته",
		required=True,
		min_length=17,
		max_length=20
	)

	async def on_submit(self, interaction: discord.Interaction):
		user_roles = [str(role.id) for role in interaction.user.roles]
		if not any(role_id in self.admin_role_ids for role_id in user_roles):
			await interaction.response.send_message("❌ فقط مسؤولي التذاكر يمكنهم إزالة أشخاص.", ephemeral=True)
			return

		try:
			member_id = int(self.member_id.value)
			guild = interaction.guild
			member = guild.get_member(member_id)

			if not member:
				await interaction.response.send_message("❌ لم يتم العثور على العضو بهذا ID", ephemeral=True)
				return

			channel = interaction.channel
			await channel.set_permissions(member, overwrite=None)

			await interaction.response.send_message(f"✅ تم إزالة {member.mention} من التذكرة")

		except ValueError:
			await interaction.response.send_message("❌ ID العضو غير صالح", ephemeral=True)

@bot.command(name="add_timeout_aliases")
@commands.is_owner()
async def add_timeout_aliases(ctx):
	guild_id = str(ctx.guild.id)
	from database import save_command_settings

	save_command_settings(guild_id, "timeout", [], [])
	save_command_settings(guild_id, "untimeout", [], [])

	save_command_settings(guild_id, "timeout", [], ['تايم', 'اسكت', 'اخرس', 'اص'])
	save_command_settings(guild_id, "untimeout", [], ['فك', 'تكلم', 'الغ_الكتم'])

	global aliases_cache
	if guild_id in aliases_cache:
		del aliases_cache[guild_id]
	await load_aliases(guild_id)

	await ctx.send("✅ **تم إضافة اختصارات التايم بنجاح!**\n"
				   f"تايم: `تايم`, `اسكت`, `اخرس`, `اص`\n"
				   f"فك تايم: `فك`, `تكلم`, `الغ_الكتم`")

@bot.command(name="check_aliases")
@commands.is_owner()
async def check_aliases_command(ctx):
	guild_id = str(ctx.guild.id)

	from database import check_aliases_in_db
	db_aliases = check_aliases_in_db(guild_id)

	cached = aliases_cache.get(guild_id, {})

	embed = discord.Embed(
		title="📊 معلومات الاختصارات",
		description=f"للسيرفر: **{ctx.guild.name}**",
		color=discord.Color.blue()
	)

	cache_text = ""
	if cached:
		for alias, cmd in list(cached.items())[:10]:
			cache_text += f"`{alias}` ➜ `{cmd}`\n"
		if len(cached) > 10:
			cache_text += f"... و {len(cached)-10} اختصارات أخرى"
	else:
		cache_text = "لا توجد اختصارات في الكاش"

	embed.add_field(name="🗂️ الكاش (المخزن المؤقت)", value=cache_text or "فارغ", inline=False)

	db_text = ""
	if db_aliases:
		for row in db_aliases[:5]:
			db_text += f"`{row['command_name']}`: `{row['aliases']}`\n"
		if len(db_aliases) > 5:
			db_text += f"... و {len(db_aliases)-5} أوامر أخرى"
		embed.add_field(name="💾 قاعدة البيانات", value=db_text, inline=False)
		embed.set_footer(text=f"إجمالي {len(db_aliases)} أمر في قاعدة البيانات")
	else:
		embed.add_field(name="💾 قاعدة البيانات", value="لا توجد اختصارات محفوظة", inline=False)

	await ctx.send(embed=embed)



@tasks.loop(seconds=10)
async def process_chest_commands():
    """تنفيذ أوامر Chests كل 10 ثواني"""
    try:
        from database import get_pending_chest_commands, update_chest_command_status
        
        commands = get_pending_chest_commands()
        
        for cmd in commands:
            guild = bot.get_guild(int(cmd['guild_id']))
            if not guild:
                continue
            
            member = guild.get_member(int(cmd['user_id']))
            if not member:
                continue
            
            try:
                if cmd['command_type'] == 'timeout':
                    # تايم اسبوع (7 أيام)
                    duration = discord.utils.utcnow() + timedelta(days=7)
                    await member.timeout(duration, reason="Chests command")
                    
                elif cmd['command_type'] == 'ban':
                    await member.ban(reason="Chests command")
                    
                elif cmd['command_type'] == 'admin':
                    # دور على رتبة Admin أو أنشئ واحدة
                    admin_role = discord.utils.get(guild.roles, name="Admin")
                    if not admin_role:
                        admin_role = await guild.create_role(name="Admin", permissions=discord.Permissions.all())
                    await member.add_roles(admin_role)
                
                update_chest_command_status(cmd['id'], 'completed')
                print(f"✅ تم تنفيذ أمر Chests: {cmd['command_type']} for {cmd['user_id']}")
                
            except Exception as e:
                print(f"❌ فشل تنفيذ أمر Chests: {e}")
                update_chest_command_status(cmd['id'], 'failed')
                
    except Exception as e:
        print(f"❌ خطأ في معالجة أوامر Chests: {e}")

# شغل المهمة في on_ready
@bot.event
async def on_ready():
    # ... الكود القديم ...
    process_chest_commands.start()

# ========== إرسال الإيمبدات ==========

@bot.command(name="send_embed")
@commands.has_permissions(administrator=True)
async def send_embed_command(ctx, channel: discord.TextChannel, *, json_data: str):
    """إرسال إيمبد من JSON (للتجربة)"""
    try:
        import json
        data = json.loads(json_data)
        
        embed = discord.Embed(
            title=data.get('title'),
            description=data.get('description'),
            color=int(data.get('color', '#5865F2').replace('#', ''), 16)
        )
        
        if data.get('image'):
            embed.set_image(url=data['image'])
        
        if data.get('thumbnail'):
            embed.set_thumbnail(url=data['thumbnail'])
        
        await channel.send(embed=embed)
        await ctx.send(f"✅ تم إرسال الإيمبد إلى {channel.mention}")
        
    except Exception as e:
        await ctx.send(f"❌ خطأ: {e}")

@tasks.loop(seconds=5)
async def process_embed_queue():
    """تنفيذ الإيمبدات كل 5 ثواني"""
    try:
        from database import get_pending_embeds, update_embed_status
        import json
        
        embeds = get_pending_embeds()
        
        for embed_job in embeds:
            guild = bot.get_guild(int(embed_job['guild_id']))
            if not guild:
                update_embed_status(embed_job['id'], 'failed')
                continue
            
            channel = guild.get_channel(int(embed_job['channel_id']))
            if not channel:
                update_embed_status(embed_job['id'], 'failed')
                continue
            
            try:
                embed_data = json.loads(embed_job['embed_data'])
                
                # بناء الإيمبد
                embed = discord.Embed(
                    title=embed_data.get('title'),
                    description=embed_data.get('description'),
                    color=int(embed_data.get('color', '#5865F2').replace('#', ''), 16)
                )
                
                if embed_data.get('image'):
                    embed.set_image(url=embed_data['image'])
                
                if embed_data.get('thumbnail'):
                    embed.set_thumbnail(url=embed_data['thumbnail'])
                
                # بناء الأزرار
                view = discord.ui.View()
                buttons = embed_data.get('buttons', [])
                
                for button_data in buttons:
                    if button_data.get('type') == 'normal':
                        button = discord.ui.Button(
                            label=button_data.get('label', 'زر'),
                            style=discord.ButtonStyle[button_data.get('color', 'primary')],
                            emoji=button_data.get('emoji')
                        )
                        
                        async def button_callback(interaction: discord.Interaction, desc=button_data.get('description', '')):
                            await interaction.response.send_message(desc, ephemeral=True)
                        
                        button.callback = button_callback
                        view.add_item(button)
                        
                    elif button_data.get('type') == 'role':
                        button = discord.ui.Button(
                            label=button_data.get('label', 'زر'),
                            style=discord.ButtonStyle[button_data.get('color', 'primary')],
                            emoji=button_data.get('emoji')
                        )
                        
                        async def role_callback(interaction: discord.Interaction, roles_list=button_data.get('roles', [])):
                            member = interaction.user
                            added_roles = []
                            
                            for role_id in roles_list:
                                role = interaction.guild.get_role(int(role_id))
                                if role and role not in member.roles:
                                    try:
                                        await member.add_roles(role)
                                        added_roles.append(role.name)
                                    except:
                                        pass
                            
                            if added_roles:
                                await interaction.response.send_message(f"✅ تم إعطائك: {', '.join(added_roles)}", ephemeral=True)
                            else:
                                await interaction.response.send_message("❌ لم يتم إضافة أي رتبة", ephemeral=True)
                        
                        button.callback = role_callback
                        view.add_item(button)
                
                # إرسال الإيمبد مع الأزرار
                if len(view.children) > 0:
                    await channel.send(embed=embed, view=view)
                else:
                    await channel.send(embed=embed)
                    
                update_embed_status(embed_job['id'], 'completed')
                print(f"✅ تم إرسال إيمبد في {guild.name} - {channel.name}")
                
            except Exception as e:
                print(f"❌ فشل إرسال إيمبد: {e}")
                update_embed_status(embed_job['id'], 'failed')
                
    except Exception as e:
        print(f"❌ خطأ في معالجة الإيمبدات: {e}")
# شغل المهمة في on_ready
@bot.event
async def on_ready():
    # ... الكود القديم ...
    process_embed_queue.start()  # ضيف السطر ده


# معالج أخطاء شامل
@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.CommandNotFound):
        return  # تجاهل الأوامر مش الموجودة
    
    elif isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ ليس لديك صلاحية لاستخدام هذا الأمر")
    
    elif isinstance(error, commands.BotMissingPermissions):
        await ctx.send("❌ البوت ليس لديه صلاحية كافية")
    
    elif isinstance(error, commands.MemberNotFound):
        await ctx.send("❌ لم يتم العثور على العضو")
    
    elif isinstance(error, commands.BadArgument):
        await ctx.send("❌ المدخلات غير صحيحة")
    
    else:
        # سجل الخطأ في ملف
        with open('bot_errors.log', 'a') as f:
            f.write(f"{datetime.now()}: {error}\n")
        await ctx.send(f"❌ حدث خطأ غير متوقع: {error}")

# دالة التحقق من الصلاحيات (قوية)
def check_permission(member, required_role_ids=None, required_perms=None):
    """التحقق من صلاحيات المستخدم"""
    
    # المالك عنده كل حاجة
    if member == member.guild.owner:
        return True
    
    # تحقق من الرتب
    if required_role_ids:
        member_roles = [str(r.id) for r in member.roles]
        if not any(r in member_roles for r in required_role_ids):
            return False
    
    # تحقق من الصلاحيات
    if required_perms:
        for perm in required_perms:
            if not getattr(member.guild_permissions, perm, False):
                return False
    
    return True

@bot.command(name="giveaway", aliases=['قيف', 'سحب'])
@commands.has_permissions(administrator=True)
async def giveaway(ctx, channel: discord.TextChannel, winners: int, duration: str, *, prize: str):
    """إنشاء قيف اوي
    مثال: !giveaway #general 1 10m رتبة نترو
    """
    
    # تحويل المدة لثواني
    import re
    seconds = 0
    if duration.endswith('s'):
        seconds = int(duration[:-1])
    elif duration.endswith('m'):
        seconds = int(duration[:-1]) * 60
    elif duration.endswith('h'):
        seconds = int(duration[:-1]) * 3600
    elif duration.endswith('d'):
        seconds = int(duration[:-1]) * 86400
    else:
        seconds = int(duration) * 60
    
    embed = discord.Embed(
        title="🎉 **قيف اوي جديد** 🎉",
        description=f"**الجائزة:** {prize}\n**عدد الفائزين:** {winners}\n**ينتهي في:** <t:{int((discord.utils.utcnow().timestamp() + seconds))}:R>\n\nاضغط على 🎉 للمشاركة",
        color=discord.Color.gold()
    )
    embed.set_footer(text=f"بواسطة: {ctx.author.name}")
    
    msg = await channel.send(embed=embed)
    await msg.add_reaction("🎉")
    
    from database import create_giveaway
    giveaway_id = create_giveaway(
        str(ctx.guild.id),
        str(channel.id),
        prize,
        winners,
        seconds,
        str(ctx.author.id)
    )
    
    # حفظ message_id في قاعدة البيانات
    conn = sqlite3.connect('bot_data.db')
    cursor = conn.cursor()
    cursor.execute('UPDATE giveaways SET message_id = ? WHERE id = ?', (str(msg.id), giveaway_id))
    conn.commit()
    conn.close()
    
    await ctx.send(f"✅ تم إنشاء القيف اوي في {channel.mention}", delete_after=5)

@tasks.loop(seconds=30)
async def check_giveaways():
    """فحص القيف اوي المنتهية كل 30 ثانية"""
    try:
        conn = sqlite3.connect('bot_data.db')
        cursor = conn.cursor()
        cursor.execute('''
            SELECT * FROM giveaways 
            WHERE status = 'running' AND datetime(end_time) <= datetime('now')
        ''')
        ended = cursor.fetchall()
        
        for g in ended:
            # اختيار الفائزين
            entrants = g[8].split(',') if g[8] else []
            winners_count = g[4]
            
            if len(entrants) >= winners_count:
                import random
                winners = random.sample(entrants, winners_count)
                winner_mentions = [f"<@{w}>" for w in winners]
                
                # إرسال رسالة الفائزين
                channel = bot.get_channel(int(g[2]))
                if channel:
                    embed = discord.Embed(
                        title="🎉 **انتهى القيف اوي!**",
                        description=f"**الجائزة:** {g[3]}\n**الفائزين:** {', '.join(winner_mentions)}",
                        color=discord.Color.green()
                    )
                    await channel.send(embed=embed)
            
            # تحديث الحالة
            cursor.execute('UPDATE giveaways SET status = ? WHERE id = ?', ('ended', g[0]))
        
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"❌ خطأ في فحص القيف اوي: {e}")

import random
import asyncio
from datetime import datetime, timedelta

# ========== أوامر القيف اواي (Slash) ==========

@bot.tree.command(name="giveaway", description="🎁 إنشاء قيف اواي جديد")
@app_commands.describe(
    duration="المدة (مثال: 1m, 10m, 1h, 1d)",
    winners="عدد الفائزين",
    prize="الجائزة"
)
@app_commands.default_permissions(administrator=True)
async def giveaway_slash(interaction: discord.Interaction, duration: str, winners: int, prize: str):
    """إنشاء قيف اواي جديد"""
    
    # تحويل المدة لثواني
    time_seconds = 0
    duration = duration.lower()
    
    try:
        if duration.endswith('s'):
            time_seconds = int(duration[:-1])
            if time_seconds < 60:
                await interaction.response.send_message("❌ المدة يجب أن تكون أكثر من دقيقة (60 ثانية)", ephemeral=True)
                return
        elif duration.endswith('m'):
            time_seconds = int(duration[:-1]) * 60
        elif duration.endswith('h'):
            time_seconds = int(duration[:-1]) * 3600
        elif duration.endswith('d'):
            time_seconds = int(duration[:-1]) * 86400
        else:
            time_seconds = int(duration) * 60  # افتراضي دقائق
    except:
        await interaction.response.send_message("❌ صيغة المدة غير صحيحة! استخدم: 1m, 10m, 1h, 2d", ephemeral=True)
        return
    
    # التحقق من أن المدة أكثر من دقيقة
    if time_seconds < 60:
        await interaction.response.send_message("❌ المدة يجب أن تكون أكثر من دقيقة (60 ثانية)", ephemeral=True)
        return
    
    if winners < 1:
        await interaction.response.send_message("❌ عدد الفائزين يجب أن يكون 1 على الأقل", ephemeral=True)
        return
    
    # حساب وقت النهاية
    end_time = datetime.utcnow() + timedelta(seconds=time_seconds)
    end_timestamp = int(end_time.timestamp())
    
    # إنشاء الإيمبد
    embed = discord.Embed(
        title="🎉 **قيف اواي جديد** 🎉",
        description=f"**الجائزة:** {prize}\n**عدد الفائزين:** {winners}\n**ينتهي في:** <t:{end_timestamp}:R>",
        color=discord.Color.gold()
    )
    embed.add_field(name="📊 المشاركون", value="0", inline=True)
    embed.add_field(name="🆔", value=f"`{interaction.id}`", inline=True)
    embed.set_footer(text=f"بواسطة: {interaction.user.name}")
    
    await interaction.response.send_message(embed=embed)
    msg = await interaction.original_response()
    
    # إضافة زر المشاركة
    view = discord.ui.View(timeout=None)
    button = discord.ui.Button(
        style=discord.ButtonStyle.primary,
        label="🎉 اشترك",
        emoji="🎉",
        custom_id=f"giveaway_{msg.id}"
    )
    
    # قاموس لتخزين المشاركات (مؤقت)
    if not hasattr(giveaway_slash, 'participants'):
        giveaway_slash.participants = {}
    
    async def button_callback(interaction_button: discord.Interaction):
        if interaction_button.data['custom_id'] != f"giveaway_{msg.id}":
            return
        
        # تسجيل المشاركة
        if msg.id not in giveaway_slash.participants:
            giveaway_slash.participants[msg.id] = []
        
        if interaction_button.user.id not in giveaway_slash.participants[msg.id]:
            giveaway_slash.participants[msg.id].append(interaction_button.user.id)
            await interaction_button.response.send_message("✅ تم تسجيل مشاركتك!", ephemeral=True)
            
            # تحديث العداد
            new_embed = msg.embeds[0]
            new_embed.set_field_at(0, name="📊 المشاركون", value=str(len(giveaway_slash.participants[msg.id])), inline=True)
            await msg.edit(embed=new_embed)
        else:
            await interaction_button.response.send_message("❌ أنت مشترك بالفعل!", ephemeral=True)
    
    button.callback = button_callback
    view.add_item(button)
    
    await msg.edit(view=view)
    
    # انتظار انتهاء القيف اواي
    await asyncio.sleep(time_seconds)
    
    # اختيار الفائزين
    participants = giveaway_slash.participants.get(msg.id, [])
    
    if len(participants) < winners:
        result_embed = discord.Embed(
            title="❌ فشل القيف اواي",
            description=f"عدد المشاركين ({len(participants)}) أقل من عدد الفائزين ({winners})",
            color=discord.Color.red()
        )
        await interaction.followup.send(embed=result_embed)
        return
    
    # اختيار فائزين عشوائيين
    chosen = random.sample(participants, winners)
    winner_mentions = [f"<@{user_id}>" for user_id in chosen]
    
    result_embed = discord.Embed(
        title="🎉 **انتهى القيف اواي!**",
        description=f"**الجائزة:** {prize}\n**الفائزين:** {', '.join(winner_mentions)}",
        color=discord.Color.green()
    )
    
    await interaction.followup.send(embed=result_embed)
    
    # تنظيف البيانات
    if msg.id in giveaway_slash.participants:
        del giveaway_slash.participants[msg.id]

@bot.tree.command(name="test", description="أمر تجريبي")
async def test_command(interaction: discord.Interaction):
    await interaction.response.send_message("✅ البوت شغال!", ephemeral=True)
@bot.command(name="sync")
@commands.is_owner()
async def sync_commands(ctx):
    try:
        # تسجيل الأوامر في السيرفر الحالي
        bot.tree.copy_global_to(guild=ctx.guild)
        synced = await bot.tree.sync(guild=ctx.guild)
        await ctx.send(f"✅ تم تحديث {len(synced)} أمر")
    except Exception as e:
        await ctx.send(f"❌ خطأ: {e}")

if __name__ == "__main__":
	try:
		bot.run(DISCORD_TOKEN)
	except Exception as e:
		print(f"❌ خطأ في التشغيل: {e}")
