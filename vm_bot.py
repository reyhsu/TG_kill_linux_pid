import configparser
import logging
import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
    MessageHandler,
    filters,
)
import paramiko

# Enable logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

# --- Ultimate Debugging: Print config.ini content ---
try:
    config_path = '/app/config.ini'
    logger.info(f"Attempting to read config file from: {config_path}")
    if os.path.exists(config_path):
        with open(config_path, "r") as f:
            config_content = f.read()
            logger.info("--- RAW config.ini CONTENT START ---")
            logger.info(config_content)
            logger.info("--- RAW config.ini CONTENT END ---")
    else:
        logger.error(f"CRITICAL: Config file not found at {config_path}")
except Exception as e:
    logger.error(f"CRITICAL: Error reading config.ini: {e}")
# --- End of Debugging ---

# Load configuration
config = configparser.ConfigParser()
config.read("/app/config.ini")
logger.info(f"Loaded config sections by parser: {config.sections()}")

# --- SSH Functions ---
def execute_ssh_command(hostname, username, key_filename, command, timeout=10):
    """Connects to a VM using a key file and executes a command with a timeout."""
    logger.info(f"Connecting to {hostname} as {username} (Timeout: {timeout}s)")
    logger.info(f"Executing command: {command}")
    try:
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        client.connect(hostname, username=username, key_filename=key_filename, timeout=timeout)
        stdin, stdout, stderr = client.exec_command(command)
        output = stdout.read().decode("utf-8").strip()
        error = stderr.read().decode("utf-8").strip()
        client.close()
        
        logger.info(f"[{hostname}] STDOUT: {output}")
        if error:
            logger.error(f"[{hostname}] STDERR: {error}")
            return f"Error: {error}"
            
        return output or "(No output from command)"
    except Exception as e:
        logger.error(f"Failed to connect or execute command on {hostname}: {e}")
        return f"Failed to connect to {hostname}: {e}"

# --- Telegram Handlers ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Sends a message when the command /start is issued."""
    await update.message.reply_text(
        "VM Control Bot is running. Use /status, /check, /test_ps, or /kill."
    )

async def test_ssh_connections(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Tests the SSH connection to each VM individually."""
    await update.message.reply_text("--- Testing SSH Connections ---")
    message = ""
    vm_sections = [s for s in config.sections() if s != "telegram"]
    logger.info(f"Found VM sections to test: {vm_sections}")

    if not vm_sections:
        await update.message.reply_text("No VM sections found in config.ini. Please check your configuration.")
        return

    for section in vm_sections:
        logger.info(f"Processing section: {section}")
        hostname = config[section]["hostname"]
        username = config[section]["username"]
        key_filename = config[section]["key_filename"]
        
        command = 'echo "Connection OK"'
        output = execute_ssh_command(hostname, username, key_filename, command, timeout=5)
        
        if "Connection OK" in output:
            message += f"--- {section} ({hostname}) ---\n✅ Connection Successful\n\n"
        else:
            message += f"--- {section} ({hostname}) ---\n❌ Connection Failed\nError: {output}\n\n"
    await update.message.reply_text(message)

async def check_processes(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Checks for mysqldump and mydumper processes on all VMs."""
    await update.message.reply_text("--- Checking for mysqldump/mydumper/sleep processes ---")
    message = ""
    vm_sections = [s for s in config.sections() if s != "telegram"]
    logger.info(f"Found VM sections to check: {vm_sections}")

    if not vm_sections:
        await update.message.reply_text("No VM sections found in config.ini.")
        return

    command = "sudo ps aux | grep -E 'mysqldump|mydumper|sleep' | grep -v grep"
    for section in vm_sections:
        logger.info(f"Processing section: {section}")
        hostname = config[section]["hostname"]
        username = config[section]["username"]
        key_filename = config[section]["key_filename"]
        output = execute_ssh_command(hostname, username, key_filename, command)
        message += f'--- {section} ({hostname}) ---\n{output}\n'
    await update.message.reply_text(message or "No relevant processes found on any VM.")

async def test_ps(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Tests 'sudo ps aux' on all VMs and returns all processes."""
    await update.message.reply_text("--- Testing 'sudo ps aux' on all VMs ---")
    message = ""
    vm_sections = [s for s in config.sections() if s != "telegram"]
    logger.info(f"Found VM sections for ps test: {vm_sections}")

    if not vm_sections:
        await update.message.reply_text("No VM sections found in config.ini.")
        return

    command = "sudo ps aux"
    for section in vm_sections:
        logger.info(f"Processing section: {section}")
        hostname = config[section]["hostname"]
        username = config[section]["username"]
        key_filename = config[section]["key_filename"]
        output = execute_ssh_command(hostname, username, key_filename, command)
        message += f'--- {section} ({hostname}) ---\n{output}\n\n'
    await update.message.reply_text(message)

async def kill_process_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Shows a menu to select a VM to kill a process on."""
    keyboard = [
        [InlineKeyboardButton(f"{s} ({config[s]['hostname']})", callback_data=f"kill_{s}")]
        for s in config.sections() if s != "telegram"
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("Select a VM to kill a process on:", reply_markup=reply_markup)

async def button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Parses the CallbackQuery and updates the message text."""
    query = update.callback_query
    await query.answer()
    
    data = query.data
    if data.startswith("kill_"):
        vm_section = data[5:] # Remove "kill_" prefix
        context.user_data["selected_vm"] = vm_section
        await query.edit_message_text(text=f"Selected VM: {vm_section} ({config[vm_section]['hostname']}). Please send the PID to kill.")

async def kill_pid(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Kills a process with a given PID on the selected VM."""
    if "selected_vm" not in context.user_data:
        await update.message.reply_text("Please select a VM first using /kill.")
        return

    try:
        pid = int(update.message.text)
        vm_section = context.user_data["selected_vm"]
        hostname = config[vm_section]["hostname"]
        username = config[vm_section]["username"]
        key_filename = config[vm_section]["key_filename"]
        
        command = f"sudo kill -9 {pid}"
        output = execute_ssh_command(hostname, username, key_filename, command)
        
        await update.message.reply_text(f'Kill command sent to {vm_section} ({hostname}). Output:\n{output}')
        del context.user_data["selected_vm"] # Reset for next operation

    except ValueError:
        await update.message.reply_text("Invalid PID. Please send a number.")
    except Exception as e:
        await update.message.reply_text(f"An error occurred: {e}")


def main() -> None:
    """Start the bot."""
    application = Application.builder().token(config["telegram"]["token"]).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("status", test_ssh_connections))
    application.add_handler(CommandHandler("check", check_processes))
    application.add_handler(CommandHandler("test_ps", test_ps))
    application.add_handler(CommandHandler("kill", kill_process_menu))
    application.add_handler(CallbackQueryHandler(button))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, kill_pid))


    application.run_polling()

if __name__ == "__main__":
    main()
