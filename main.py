import os
import discord
from discord.ext import commands
from discord.ui import Button, View
import re

from myserver import server_on

# ==========================================
# ⚙️ ตั้งค่า (เอา Token และ ID มาใส่ตรงนี้)
# ==========================================

TARGET_CHANNEL_ID = 1472179485670641788  # เปลี่ยนเป็น ID ห้องของบอท 64BIT
TARGET_MESSAGE_ID = 1472200163438100657  # เปลี่ยนเป็น ID ข้อความรายชื่อ

# ==========================================
# 🤖 ตัวแปรเก็บข้อมูล
# ==========================================
dashboard_data = {
    "runner": "รอการระบุ...", 
    "city": [], "desert": [], "afk": [], "off_duty": [], "story": [], "cache": []
}

# ตัวแปรนี้เอาไว้จำว่า "กระดานของเรา" คือข้อความไหน
my_dashboard = None 

# ตั้งค่า Bot & Intents
intents = discord.Intents.default()
intents.message_content = True # ต้องเปิดใน Developer Portal ด้วย
bot = commands.Bot(command_prefix='!', intents=intents)

# ==========================================
# 1️⃣ ฟังก์ชันดึงชื่อ (Scraper)
# ==========================================
async def scrape_medic_names(guild):
    try:
        channel = guild.get_channel(TARGET_CHANNEL_ID)
        if not channel: 
            print("❌ หาห้องไม่เจอ")
            return False
        
        try:
            msg = await channel.fetch_message(TARGET_MESSAGE_ID)
        except: 
            print("❌ หาข้อความไม่เจอ")
            return False

        if not msg.embeds: return False

        description = msg.embeds[0].description
        extracted_names = []
        
        # แกะชื่อจากข้อความ
        lines = description.split('\n')
        for line in lines:
            # Regex: หาข้อความข้างหน้า " - "
            match = re.search(r'^(.*?)(?=\s-\s)', line)
            if match:
                name = match.group(1).strip()
                # กรองคำที่ไม่ใช่ชื่อคน
                if name and "รายชื่อ" not in name:
                    extracted_names.append(name)
        
        dashboard_data['city'] = extracted_names
        return True

    except Exception as e:
        print(f"Error scraping: {e}")
        return False

# ==========================================
# 2️⃣ ฟังก์ชันสร้างหน้าจอ (UI)
# ==========================================
def create_dashboard_embed():
    def fmt_list(data_list, empty_text="-"):
        if not data_list: return empty_text
        return "\n".join([f"⏹ {name}" for name in data_list])

    embed = discord.Embed(
        title="📋 กระดานสถานะปัจจุบัน",
        description=(
            f"👑 **ผู้กำลังรันเคส**\n**{dashboard_data['runner']}**\n\n"
            f"🟢 **กำลังเข้าเวร (ในเมือง) — {len(dashboard_data['city'])} คน**\n{fmt_list(dashboard_data['city'], 'ไม่มีใครเข้าเวรในเมือง')}\n\n"
            f"🏖️ **กำลังเข้าเวร (ทะเลทราย) — {len(dashboard_data['desert'])} คน**\n{fmt_list(dashboard_data['desert'], 'ไม่มีใครเข้าเวรทะเลทราย')}\n\n"
            f"💤 **กำลังแหม่**\n{fmt_list(dashboard_data['afk'], 'ไม่มีคนแหม่')}\n\n"
            f"🏃 **ออกเวรในประเทศ**\n{fmt_list(dashboard_data['off_duty'], 'ไม่มีคนออกเวร')}\n\n"
        ),
        color=0x2b2d31
    )
    embed.set_footer(text="ระบบ Auto Update ทำงานอยู่ ✅", icon_url="https://i.imgur.com/AfFp7pu.png")
    return embed

class ControlPanel(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="อัปเดตรายชื่อ", style=discord.ButtonStyle.primary, emoji="🔄", custom_id="btn_refresh")
    async def refresh_callback(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        await scrape_medic_names(interaction.guild)
        await interaction.message.edit(embed=create_dashboard_embed())
        await interaction.followup.send(content="✅ อัปเดตข้อมูลสำเร็จ", ephemeral=True)

    @discord.ui.button(label="เลิกรันเคส", style=discord.ButtonStyle.danger, emoji="🔴", custom_id="btn_stop")
    async def stop_callback(self, interaction: discord.Interaction, button: discord.ui.Button):
        dashboard_data['runner'] = "ว่าง"
        await interaction.response.edit_message(embed=create_dashboard_embed())

# ==========================================
# 🔥 ส่วนอัปเดตอัตโนมัติ (Auto Update) 🔥
# ==========================================
@bot.event
async def on_message_edit(before, after):
    # ถ้าข้อความที่ถูกแก้ คือข้อความของบอท 64BIT
    if after.id == TARGET_MESSAGE_ID:
        print(f"⚡ ตรวจพบการเปลี่ยนแปลง! กำลังอัปเดต...")
        
        # ดึงข้อมูลใหม่
        success = await scrape_medic_names(after.guild)
        
        # ถ้าดึงได้ และเรามีบอร์ดเปิดอยู่ -> แก้ไขบอร์ดเราให้ตรงกัน
        if success and my_dashboard:
            try:
                await my_dashboard.edit(embed=create_dashboard_embed())
                print("✅ อัปเดตบอร์ดอัตโนมัติเรียบร้อย")
            except Exception as e:
                print(f"❌ อัปเดตบอร์ดไม่สำเร็จ: {e}")

@bot.command()
async def setup(ctx):
    global my_dashboard
    embed = create_dashboard_embed()
    view = ControlPanel()
    # ส่งข้อความไป และจำไว้ในตัวแปร my_dashboard
    my_dashboard = await ctx.send(embed=embed, view=view)

@bot.event
async def on_ready():
    print(f'✅ บอทออนไลน์: {bot.user}')

server_on()

# รันบอท
bot.run(os.getenv('TOKEN'))