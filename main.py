import discord
from discord.ext import commands
from discord import app_commands
import asyncio
import random
import re
import math
from datetime import datetime, timedelta

# Конфигурация
GUILD_ID = 1505642025993633812
LOG_CHANNEL_ID = 1516544925703864601
JOIN_LEAVE_LOG_ID = 1516544930162540774
WARN_CHANNEL_ID = 1516544872658632867
WELCOME_RULES = 1516544873950347294
WELCOME_INFO = 1516544869969952950
WELCOME_CHAT = 1516544875137339392
FIX_ROLE_ID = 1516544778668605510

intents = discord.Intents.all()
bot = commands.Bot(command_prefix='!', intents=intents)
tree = bot.tree

# Хранилище данных (в реальном проекте используйте БД)
warnings = {}
mutes = {}
temp_roles = {}

# -------------------- ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ --------------------
async def send_log(ctx_or_interaction, content):
    channel = bot.get_channel(LOG_CHANNEL_ID)
    if channel:
        await channel.send(content)

async def send_join_log(member, action):
    channel = bot.get_channel(JOIN_LEAVE_LOG_ID)
    if channel:
        await channel.send(f"**{action}** {member.mention} ({member})")

async def send_warn_log(member, reason, action, duration=None):
    channel = bot.get_channel(WARN_CHANNEL_ID)
    if channel:
        msg = f"🔔 **{member.mention}** получил предупреждение.\nПричина: {reason}\nДействие: {action}"
        if duration:
            msg += f"\nДлительность: {duration}"
        await channel.send(msg)

# -------------------- СОБЫТИЯ --------------------
@bot.event
async def on_ready():
    await tree.sync(guild=discord.Object(id=GUILD_ID))
    print(f'Бот запущен как {bot.user}')
    await send_log(None, "Бот запущен и синхронизирован")

@bot.event
async def on_member_join(member):
    # Приветствие в ЛС
    try:
        await member.send(
            f"**{member.display_name}** приветствуем на нашем сервере **{member.guild.name}** !\n"
            "**Обязательно!**\n"
            f"📖 - Прочитай <#{WELCOME_RULES}>!\n"
            f"📓 - Узнай побольше о нашем сервере! <#{WELCOME_INFO}>\n"
            f"💬 - Поздоровался(ась) бы ты с другими участниками! <#{WELCOME_CHAT}>"
        )
    except:
        pass
    await send_join_log(member, "✅ Присоединился")

@bot.event
async def on_member_remove(member):
    await send_join_log(member, "❌ Покинул сервер")

@bot.event
async def on_command_completion(ctx):
    await send_log(ctx, f"Команда выполнена: {ctx.author} использовал {ctx.command}")

@bot.event
async def on_command_error(ctx, error):
    await send_log(ctx, f"Ошибка: {ctx.author} -> {error}")

# -------------------- ФИЛЬТРЫ АВТОМОДЕРАЦИИ --------------------
@bot.event
async def on_message(message):
    if message.author.bot or not message.guild:
        await bot.process_commands(message)
        return

    # Фильтр ссылок (приглашения, скам)
    if re.search(r"(discord\.gg|discordapp\.com/invite|http[s]?://)", message.content):
        await message.delete()
        await message.author.send("❌ Нельзя отправлять ссылки на этом сервере!")
        return

    # Фильтр мата
    bad_words = ["дурак", "идиот", "тупой"]  # пример
    if any(word in message.content.lower() for word in bad_words):
        await message.delete()
        warn_user(message.author, "Использование мата", "Мьют", "1 час")
        return

    # Caps Lock (больше 70% заглавных)
    if len(message.content) > 10 and sum(1 for c in message.content if c.isupper()) / len(message.content) > 0.7:
        await message.delete()
        await message.author.send("🔇 Не кричите! (Caps Lock)")
        return

    # Повторы (3+ одинаковых сообщений)
    # (упрощённо — для примера)
    await bot.process_commands(message)

# -------------------- СИСТЕМА ПРЕДУПРЕЖДЕНИЙ --------------------
async def warn_user(member, reason, action, duration=None):
    if member.id not in warnings:
        warnings[member.id] = []
    warnings[member.id].append({"reason": reason, "date": datetime.now()})
    warn_count = len(warnings[member.id])
    
    await send_warn_log(member, reason, action, duration)
    
    # Автонаказания
    if warn_count == 3:
        await member.timeout(timedelta(hours=1), reason="3 предупреждения")
        await member.send("⏰ Вы получили мьют на 1 час за 3 предупреждения.")
    elif warn_count == 10:
        await member.kick(reason="10 предупреждений")
        await member.send("🚫 Вы были кикнуты за 10 предупреждений.")
    elif warn_count == 13:
        await member.ban(reason="13 предупреждений", delete_message_days=0)
        await member.send("🚫 Вы были забанены за 13 предупреждений.")

# -------------------- КОМАНДЫ МОДЕРАЦИИ --------------------
@bot.command(name="мыть")
@commands.has_permissions(moderate_members=True)
async def mute_cmd(ctx, member: discord.Member, duration: str, *, reason="Не указана"):
    """Заглушить участника (пример: !мыть @user 1h спам)"""
    try:
        seconds = parse_duration(duration)
        await member.timeout(timedelta(seconds=seconds), reason=reason)
        await ctx.send(f"✅ {member.mention} замьючен на {duration}.")
        await member.send(f"🔇 Вы были замьючены на {duration} по причине: {reason}")
    except:
        await ctx.send("❌ Неверный формат времени. Используйте: 1h, 30m, 1d")

@bot.command(name="размыть")
@commands.has_permissions(moderate_members=True)
async def unmute_cmd(ctx, member: discord.Member):
    """Снять мьют"""
    await member.timeout(None)
    await ctx.send(f"✅ {member.mention} размьючен.")
    await member.send(f"✅ Вы были размьючены {ctx.author.mention}")

@bot.command(name="бан")
@commands.has_permissions(ban_members=True)
async def ban_cmd(ctx, member: discord.Member, *, reason="Не указана"):
    await member.ban(reason=reason, delete_message_days=0)
    await ctx.send(f"✅ {member.mention} забанен.")
    await send_log(ctx, f"Бан: {member} {reason}")

@bot.command(name="разбан")
@commands.has_permissions(ban_members=True)
async def unban_cmd(ctx, user_id: int):
    user = await bot.fetch_user(user_id)
    await ctx.guild.unban(user)
    await ctx.send(f"✅ {user} разбанен.")

@bot.command(name="кик")
@commands.has_permissions(kick_members=True)
async def kick_cmd(ctx, member: discord.Member, *, reason="Не указана"):
    await member.kick(reason=reason)
    await ctx.send(f"✅ {member.mention} кикнут.")

@bot.command(name="пред")
@commands.has_permissions(moderate_members=True)
async def warn_cmd(ctx, member: discord.Member, *, reason="Не указана"):
    await warn_user(member, reason, "Предупреждение", None)
    await ctx.send(f"⚠️ {member.mention} выдано предупреждение.")

@bot.command(name="преды")
@commands.has_permissions(moderate_members=True)
async def list_warns(ctx, member: discord.Member):
    warns = warnings.get(member.id, [])
    if not warns:
        await ctx.send(f"✅ У {member.mention} нет предупреждений.")
    else:
        text = "\n".join([f"- {w['reason']} ({w['date']})" for w in warns])
        await ctx.send(f"⚠️ Предупреждения {member.mention}:\n{text}")

@bot.command(name="снятьпред")
@commands.has_permissions(moderate_members=True)
async def remove_warn(ctx, member: discord.Member, index: int):
    if member.id in warnings and 0 <= index-1 < len(warnings[member.id]):
        removed = warnings[member.id].pop(index-1)
        await ctx.send(f"✅ Снято предупреждение: {removed['reason']}")
    else:
        await ctx.send("❌ Неверный индекс.")

@bot.command(name="сброспред")
@commands.has_permissions(moderate_members=True)
async def clear_warns(ctx, member: discord.Member):
    warnings[member.id] = []
    await ctx.send(f"✅ Все предупреждения {member.mention} сброшены.")

@bot.command(name="очистить")
@commands.has_permissions(manage_messages=True)
async def clear_cmd(ctx, amount: int):
    await ctx.channel.purge(limit=amount+1)
    await ctx.send(f"✅ Удалено {amount} сообщений.", delete_after=5)

@bot.command(name="слоумод")
@commands.has_permissions(manage_messages=True)
async def slowmode_cmd(ctx, seconds: int):
    await ctx.channel.edit(slowmode_delay=seconds)
    await ctx.send(f"✅ Slowmode установлен на {seconds} сек.")

# -------------------- МУЗЫКА (ПРИМЕР) --------------------
queue = []
current_song = None

@bot.command(name="плей")
async def play_cmd(ctx, *, query):
    global current_song
    if not ctx.author.voice:
        await ctx.send("❌ Вы не в голосовом канале.")
        return
    if not ctx.voice_client:
        await ctx.author.voice.channel.connect()
    queue.append(query)
    await ctx.send(f"🎵 Добавлено в очередь: {query}")
    if len(queue) == 1 and not current_song:
        await play_next(ctx)

async def play_next(ctx):
    global current_song
    if queue:
        current_song = queue.pop(0)
        await ctx.send(f"▶️ Сейчас играет: {current_song}")
        # Здесь бы вставить реальный плеер
    else:
        current_song = None

@bot.command(name="скип")
async def skip_cmd(ctx):
    global current_song
    if ctx.voice_client and ctx.voice_client.is_playing():
        ctx.voice_client.stop()
        await ctx.send("⏭ Пропущено.")
        await play_next(ctx)
    else:
        await ctx.send("❌ Ничего не играет.")

@bot.command(name="очередь")
async def queue_cmd(ctx):
    if queue:
        await ctx.send(f"📜 Очередь: {', '.join(queue)}")
    else:
        await ctx.send("📭 Очередь пуста.")

@bot.command(name="пауза")
async def pause_cmd(ctx):
    if ctx.voice_client and ctx.voice_client.is_playing():
        ctx.voice_client.pause()
        await ctx.send("⏸ Пауза.")

@bot.command(name="старт")
async def resume_cmd(ctx):
    if ctx.voice_client and ctx.voice_client.is_paused():
        ctx.voice_client.resume()
        await ctx.send("▶️ Продолжаем.")

@bot.command(name="стоп")
async def stop_cmd(ctx):
    if ctx.voice_client:
        await ctx.voice_client.disconnect()
        queue.clear()
        await ctx.send("⏹ Остановлено.")

@bot.command(name="громкость")
async def volume_cmd(ctx, vol: int):
    if ctx.voice_client and ctx.voice_client.source:
        ctx.voice_client.source.volume = vol / 100
        await ctx.send(f"🔊 Громкость: {vol}%")

# -------------------- РЕЙТИНГ (ПРИМЕР) --------------------
xp = {}

@bot.command(name="ранг")
async def rank_cmd(ctx, member: discord.Member = None):
    if not member:
        member = ctx.author
    x = xp.get(member.id, 0)
    await ctx.send(f"📊 {member.mention} имеет {x} опыта.")

@bot.command(name="лидеры")
async def leaderboard_cmd(ctx):
    sorted_xp = sorted(xp.items(), key=lambda x: x[1], reverse=True)[:10]
    text = "🏆 Топ участников:\n" + "\n".join([f"{i+1}. <@{uid}> - {x}" for i, (uid, x) in enumerate(sorted_xp)])
    await ctx.send(text)

@bot.command(name="опыт")
@commands.has_permissions(administrator=True)
async def add_xp(ctx, member: discord.Member, amount: int):
    xp[member.id] = xp.get(member.id, 0) + amount
    await ctx.send(f"✅ Добавлено {amount} опыта {member.mention}")

@bot.command(name="уровень")
@commands.has_permissions(administrator=True)
async def set_level(ctx, member: discord.Member, level: int):
    xp[member.id] = level * 100
    await ctx.send(f"✅ Уровень {member.mention} установлен на {level}")

# -------------------- ИНФОРМАЦИОННЫЕ --------------------
@bot.command(name="инфо")
async def info_cmd(ctx):
    await ctx.send(f"ℹ️ {bot.user.name} — бот для модерации и развлечений.")

@bot.command(name="стат")
async def stats_cmd(ctx):
    await ctx.send(f"📈 Участников: {ctx.guild.member_count}")

@bot.command(name="сервер")
async def server_info_cmd(ctx):
    guild = ctx.guild
    await ctx.send(f"🏠 {guild.name}\nУчастников: {guild.member_count}\nСоздан: {guild.created_at}")

@bot.command(name="юзер")
async def user_info_cmd(ctx, member: discord.Member = None):
    if not member:
        member = ctx.author
    await ctx.send(f"👤 {member}\nID: {member.id}\nПрисоединился: {member.joined_at}")

@bot.command(name="аватар")
async def avatar_cmd(ctx, member: discord.Member = None):
    if not member:
        member = ctx.author
    await ctx.send(member.display_avatar.url)

# -------------------- УТИЛИТЫ --------------------
@bot.command(name="ранд")
async def random_cmd(ctx, min_val: int, max_val: int):
    await ctx.send(f"🎲 Случайное число: {random.randint(min_val, max_val)}")

@bot.command(name="t")
async def translit_cmd(ctx, *, text):
    # Простейший транслит (пример)
    trans = {"a": "а", "b": "б"}  # добавьте полный словарь
    result = "".join(trans.get(c, c) for c in text.lower())
    await ctx.send(result)

@bot.command(name="вычислить")
async def calc_cmd(ctx, *, expr):
    try:
        result = eval(expr)
        await ctx.send(f"📐 {expr} = {result}")
    except:
        await ctx.send("❌ Ошибка в выражении.")

@bot.command(name="эмоция")
async def emoji_info_cmd(ctx, emoji: discord.Emoji):
    await ctx.send(f"🆔 {emoji.name} - {emoji.id}")

@bot.command(name="бонус")
async def bonus_cmd(ctx):
    await ctx.send("🎁 Бонусные функции: доступны на сервере.")

# -------------------- ВЕСЁЛОЕ --------------------
@bot.command(name="монетка")
async def coin_cmd(ctx):
    await ctx.send(random.choice(["Орёл", "Решка"]))

@bot.command(name="шар")
async def eightball_cmd(ctx, *, question):
    answers = ["Да", "Нет", "Возможно", "Не знаю"]
    await ctx.send(f"🎱 {random.choice(answers)}")

@bot.command(name="пёс")
async def dog_cmd(ctx):
    await ctx.send("🐶 Собачка (фото)")  # Можно вставить реальное API

@bot.command(name="кот")
async def cat_cmd(ctx):
    await ctx.send("🐱 Котик (фото)")

@bot.command(name="лис")
async def fox_cmd(ctx):
    await ctx.send("🦊 Лисичка (фото)")

# -------------------- FIX (СИНХРОНИЗАЦИЯ) --------------------
@tree.command(name="fix", description="Синхронизировать команды", guild=discord.Object(id=GUILD_ID))
async def fix_slash(interaction: discord.Interaction):
    if interaction.user.get_role(FIX_ROLE_ID):
        await tree.sync(guild=discord.Object(id=GUILD_ID))
        await interaction.response.send_message("✅ Команды синхронизированы!", ephemeral=True)
    else:
        await interaction.response.send_message("❌ У вас нет прав на эту команду.", ephemeral=True)

# -------------------- ХЕЛП (ОТПРАВКА В ЛС) --------------------
@bot.command(name="хелп")
async def help_cmd(ctx):
    help_text = (
        "**Информация:** !инфо !стат !сервер !юзер\n"
        "**Модерирование:** !мыть !размыть !бан !разбан !кик !пред !преды !снятьпред !сброспред !очистить !слоумод\n"
        "**Рейтинг:** !ранг !лидеры !опыт !уровень\n"
        "**Музыка:** !плей !скип !очередь !пауза !старт !стоп !громкость\n"
        "**Весёлое:** !монетка !шар !пёс !кот !лис\n"
        "**Утилиты:** !аватар !ранд !t !вычислить !эмоция !бонус"
    )
    try:
        await ctx.author.send(help_text)
        await ctx.send(f"{ctx.author.mention}, я отправил список команд тебе в личку :101864internet:")
    except:
        await ctx.send("❌ Не могу отправить ЛС, включите приём сообщений.")

# -------------------- ЗАПУСК --------------------
def parse_duration(duration):
    """Парсит время вида 1h, 30m, 1d"""
    if duration.endswith('h'):
        return int(duration[:-1]) * 3600
    elif duration.endswith('m'):
        return int(duration[:-1]) * 60
    elif duration.endswith('d'):
        return int(duration[:-1]) * 86400
    else:
        return int(duration)

if __name__ == "__main__":
    bot.run(TOKEN)
