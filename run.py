import subprocess
import sys
import os
from pathlib import Path

# Get the project root directory
PROJECT_ROOT = Path(__file__).parent

# Widget configurations
WIDGETS = {
    "1": {
        "name": "Bluetooth",
        "description": "Bluetooth device manager",
        "script": PROJECT_ROOT / "bluetooth" / "config.py",
    },
    "2": {
        "name": "Calendar",
        "description": "Calendar and date display",
        "script": PROJECT_ROOT / "calender_media" / "config.py",
    },
    "3": {
        "name": "Power Menu",
        "description": "Power profiles and brightness control",
        "script": PROJECT_ROOT / "power_menu" / "config.py",
    },
    "4": {
        "name": "Volume Control",
        "description": "Audio volume and mixer",
        "script": PROJECT_ROOT / "volume_control" / "config.py",
    },
    "5": {
        "name": "WiFi Menu",
        "description": "WiFi network manager",
        "script": PROJECT_ROOT / "wifi_menu" / "config.py",
    },
}


def print_banner():
    """Print a nice banner"""
    banner = """
╔══════════════════════════════════════╗
║     Fabric Widget Launcher           ║
╚══════════════════════════════════════╝
"""
    print(banner)


def print_menu():
    """Print the menu options"""
    print("\n=====MENU=====")
    for key, widget in WIDGETS.items():
        print(f"{key}. {widget['name']:<20} - {widget['description']}")
    print("0. Exit")
    print("==============")


def launch_widget(widget_config):
    """Launch a widget"""
    script = widget_config["script"]
    
    if not script.exists():
        print(f"\nError: Widget script not found: {script}")
        return False
    
    print(f"\nLaunching {widget_config['name']}...")
    print(f"   Script: {script}")
    
    try:
        # Launch the widget as a subprocess
        process = subprocess.Popen(
            [sys.executable, str(script)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

        print(f"   PID: {process.pid}")
        print(f"   {widget_config['name']} launched successfully!")
        print("   Press Ctrl+C to stop, or close the widget window to exit.")

        # Wait for the process to complete
        stdout, stderr = process.communicate()

        if process.returncode != 0:
            print(f"\n  Widget exited with code {process.returncode}")
            if stderr:
                print(f"   Error output:\n{stderr}")
        else:
            print(f"\n {widget_config['name']} closed normally.")

        return True

    except KeyboardInterrupt:
        print(f"\n\n  Interrupted. Stopping {widget_config['name']}...")
        process.terminate()
        process.wait(timeout=5)
        return True

    except Exception as e:
        print(f"\n Error launching widget: {e}")
        return False


def main():
    """Main function"""
    print_banner()

    while True:
        print_menu()

        try:
            choice = input("\nEnter choice: ").strip()

            if choice == "0":
                sys.exit(0)

            if choice in WIDGETS:
                widget = WIDGETS[choice]
                launch_widget(widget)
                input("\nPress Enter to return to menu...")
            else:
                print(f"\nInvalid choice: {choice}")
                input("Press Enter to continue...")

        except KeyboardInterrupt:
            sys.exit(0)
        except EOFError:
            sys.exit(0)


if __name__ == "__main__":
    main()
