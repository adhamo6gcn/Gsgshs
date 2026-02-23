# command_handler.py
import sqlite3
import discord
from discord.ext import commands

DATABASE = 'bot_data.db'

def get_command_settings(guild_id, command_name):
    """جلب إعدادات أمر معين لسيرفر معين من قاعدة البيانات"""
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    cursor.execute('''
        SELECT allowed_roles, aliases FROM command_settings 
        WHERE guild_id = ? AND command_name = ?
    ''', (str(guild_id), command_name))
    row = cursor.fetchone()
    conn.close()
    
    if row:
        allowed_roles = row[0].split(',') if row[0] else []
        aliases = row[1].split(',') if row[1] else []
        return allowed_roles, aliases
    return [], []

def has_permission(member, allowed_role_ids):
    """التحقق مما إذا كان للعضو إحدى الرتب المسموح بها"""
    if not allowed_role_ids:  # إذا كانت القائمة فارغة، فالكل مسموح له
        return True
    member_role_ids = [str(role.id) for role in member.roles]
    return any(role_id in member_role_ids for role_id in allowed_role_ids)

async def send_error_message(ctx, text):
    """إرسال رسالة خطأ منسقة"""
    embed = discord.Embed(
        title="❌ خطأ",
        description=text,
        color=discord.Color.red()
    )
    await ctx.send(embed=embed)

def setup_command_aliases(bot):
    """إعداد الأسماء المستعارة (Aliases) للأوامر"""
    
    @bot.command(name='ban', aliases=['حظر'])
    @commands.has_permissions(ban_members=True)
    async def ban(ctx, member: discord.Member, *, reason=None):
        allowed_roles, _ = get_command_settings(ctx.guild.id, 'ban')
        if not has_permission(ctx.author, allowed_roles):
            await send_error_message(ctx, "لا تملك الصلاحية لاستخدام هذا الأمر.")
            return
        # منطق الحظر
        await member.ban(reason=reason)
        await ctx.send(f"✅ تم حظر {member.mention}")

    @bot.command(name='unban', aliases=['فك-حظر'])
    @commands.has_permissions(ban_members=True)
    async def unban(ctx, user_id: int):
        allowed_roles, _ = get_command_settings(ctx.guild.id, 'unban')
        if not has_permission(ctx.author, allowed_roles):
            await send_error_message(ctx, "لا تملك الصلاحية لاستخدام هذا الأمر.")
            return
        user = await bot.fetch_user(user_id)
        await ctx.guild.unban(user)
        await ctx.send(f"✅ تم فك حظر {user.name}")

    @bot.command(name='kick', aliases=['طرد'])
    @commands.has_permissions(kick_members=True)
    async def kick(ctx, member: discord.Member, *, reason=None):
        allowed_roles, _ = get_command_settings(ctx.guild.id, 'kick')
        if not has_permission(ctx.author, allowed_roles):
            await send_error_message(ctx, "لا تملك الصلاحية لاستخدام هذا الأمر.")
            return
        await member.kick(reason=reason)
        await ctx.send(f"✅ تم طرد {member.mention}")

    @bot.command(name='mute', aliases=['كتم'])
    @commands.has_permissions(moderate_members=True)
    async def mute(ctx, member: discord.Member, *, reason=None):
        allowed_roles, _ = get_command_settings(ctx.guild.id, 'mute')
        if not has_permission(ctx.author, allowed_roles):
            await send_error_message(ctx, "لا تملك الصلاحية لاستخدام هذا الأمر.")
            return
        # منطق الكتم (Timeout)
        await member.timeout(discord.utils.utcnow() + discord.timedelta(minutes=10), reason=reason)
        await ctx.send(f"🔇 تم كتم {member.mention}")

    @bot.command(name='unmute', aliases=['فك-كتم'])
    @commands.has_permissions(moderate_members=True)
    async def unmute(ctx, member: discord.Member):
        allowed_roles, _ = get_command_settings(ctx.guild.id, 'unmute')
        if not has_permission(ctx.author, allowed_roles):
            await send_error_message(ctx, "لا تملك الصلاحية لاستخدام هذا الأمر.")
            return
        await member.timeout(None)
        await ctx.send(f"🔊 تم فك الكتم عن {member.mention}")

    @bot.command(name='clear', aliases=['مسح'])
    @commands.has_permissions(manage_messages=True)
    async def clear(ctx, amount: int):
        allowed_roles, _ = get_command_settings(ctx.guild.id, 'clear')
        if not has_permission(ctx.author, allowed_roles):
            await send_error_message(ctx, "لا تملك الصلاحية لاستخدام هذا الأمر.")
            return
        await ctx.channel.purge(limit=amount + 1)
        await ctx.send(f"🧹 تم مسح {amount} رسالة", delete_after=3)

    @bot.command(name='lock', aliases=['قفل'])
    @commands.has_permissions(manage_channels=True)
    async def lock(ctx, channel: discord.TextChannel = None):
        allowed_roles, _ = get_command_settings(ctx.guild.id, 'lock')
        if not has_permission(ctx.author, allowed_roles):
            await send_error_message(ctx, "لا تملك الصلاحية لاستخدام هذا الأمر.")
            return
        channel = channel or ctx.channel
        await channel.set_permissions(ctx.guild.default_role, send_messages=False)
        await ctx.send(f"🔒 تم قفل القناة {channel.mention}")

    @bot.command(name='unlock', aliases=['فتح'])
    @commands.has_permissions(manage_channels=True)
    async def unlock(ctx, channel: discord.TextChannel = None):
        allowed_roles, _ = get_command_settings(ctx.guild.id, 'unlock')
        if not has_permission(ctx.author, allowed_roles):
            await send_error_message(ctx, "لا تملك الصلاحية لاستخدام هذا الأمر.")
            return
        channel = channel or ctx.channel
        await channel.set_permissions(ctx.guild.default_role, send_messages=None)
        await ctx.send(f"🔓 تم فتح القناة {channel.mention}")

    @bot.command(name='role_give', aliases=['اعطاء', 'اعط'])
    @commands.has_permissions(manage_roles=True)
    async def role_give(ctx, member: discord.Member, role: discord.Role):
        allowed_roles, _ = get_command_settings(ctx.guild.id, 'role_give')
        if not has_permission(ctx.author, allowed_roles):
            await send_error_message(ctx, "لا تملك الصلاحية لاستخدام هذا الأمر.")
            return
        
        if role >= ctx.author.top_role and ctx.author != ctx.guild.owner:
            await send_error_message(ctx, "لا يمكنك إعطاء رتبة أعلى من رتبتك.")
            return
        
        await member.add_roles(role)
        await ctx.send(f"✅ تم إعطاء {member.mention} رتبة {role.name}")

    @bot.command(name='role_remove', aliases=['ازالة', 'حذف-رتبة'])
    @commands.has_permissions(manage_roles=True)
    async def role_remove(ctx, member: discord.Member, role: discord.Role):
        allowed_roles, _ = get_command_settings(ctx.guild.id, 'role_remove')
        if not has_permission(ctx.author, allowed_roles):
            await send_error_message(ctx, "لا تملك الصلاحية لاستخدام هذا الأمر.")
            return
        
        if role >= ctx.author.top_role and ctx.author != ctx.guild.owner:
            await send_error_message(ctx, "لا يمكنك إزالة رتبة أعلى من رتبتك.")
            return
        
        await member.remove_roles(role)
        await ctx.send(f"✅ تم إزالة رتبة {role.name} من {member.mention}")

    @bot.command(name='vkick', aliases=['طرد-صوتي'])
    @commands.has_permissions(move_members=True)
    async def vkick(ctx, member: discord.Member):
        allowed_roles, _ = get_command_settings(ctx.guild.id, 'vkick')
        if not has_permission(ctx.author, allowed_roles):
            await send_error_message(ctx, "لا تملك الصلاحية لاستخدام هذا الأمر.")
            return
        if member.voice:
            await member.move_to(None)
            await ctx.send(f"🔇 تم طرد {member.mention} من الروم الصوتي")
        else:
            await ctx.send("❌ العضو ليس في روم صوتي")

    @bot.command(name='warn', aliases=['تحذير'])
    @commands.has_permissions(moderate_members=True)
    async def warn(ctx, member: discord.Member, *, reason="بدون سبب"):
        allowed_roles, _ = get_command_settings(ctx.guild.id, 'warn')
        if not has_permission(ctx.author, allowed_roles):
            await send_error_message(ctx, "لا تملك الصلاحية لاستخدام هذا الأمر.")
            return
        
        # حفظ التحذير في قاعدة البيانات (يمكنك إضافة هذا لاحقاً)
        await ctx.send(f"⚠️ تم تحذير {member.mention} - السبب: {reason}")
