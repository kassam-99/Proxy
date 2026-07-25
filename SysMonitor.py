import datetime
import time
import psutil
import platform
import os
from ServerLogs import Logs

# NOTE: plyer is an optional dependency used only for desktop notifications.
# It is imported lazily inside RealTime_Process.send_notification so that the
# system monitor runs (and this module imports) even when plyer is missing.









class Sensor:
    
    def __init__(self):
        self.LogSys = Logs()
        self.LogSys.LogEngine("FileServer_Proxy", "LogCore_SysMonitor")


    def CPU_Checker(self):
        try:
            cpu_percent = psutil.cpu_percent(interval=1)
            self.LogSys.print_and_log(f"[\u001b[35m*\u001b[0m] CPU Usage: {cpu_percent}%\n", "debug")
        except Exception as e:
            self.LogSys.print_and_log(f"[\u001b[31m!\u001b[0m] Error checking CPU usage: {e}", "error")


    def Uptime(self):
        try:
            uptime = round(time.time() - psutil.boot_time())
            self.LogSys.print_and_log(f"[\u001b[35m*\u001b[0m] System Uptime: {datetime.timedelta(seconds=uptime)}\n", "debug")
        except Exception as e:
            self.LogSys.print_and_log(f"[\u001b[31m!\u001b[0m] Error checking system uptime: {e}", "error")


    def Component_Temp_Checker(self):
        try:
            if not hasattr(psutil, "sensors_temperatures"):
                self.LogSys.print_and_log("[\u001b[31m!\u001b[0m] Temperature sensor data not available on this system.", "error")
                return
            
            self.Component_details = psutil.sensors_temperatures()
    
            if not self.Component_details:
                self.LogSys.print_and_log("[\u001b[31m!\u001b[0m] No temperature data detected.", "error")
                return
    
            self.LogSys.print_and_log("[\u001b[35m*\u001b[0m] Component Temperatures:", "debug")
            
            for i, (sensor, readings) in enumerate(self.Component_details.items()):
                self.LogSys.print_and_log(f"    [\u001b[36m{i+1}\u001b[0m] Sensor: {sensor}", "debug") 
                if readings:
                    for check in readings:
                        label = check.label if check.label else "Unnamed"
                        self.LogSys.print_and_log(
                            f"        \u001b[36m├──\u001b[0m {label}: {check.current}°C (High: {check.high if check.high else 'N/A'}°C, Critical: {check.critical if check.critical else 'N/A'}°C)",
                            "debug"
                        )
                    self.LogSys.print_and_log("\n", "debug")
                else:
                    self.LogSys.print_and_log(f"        \u001b[36m├──\u001b[0m No data available for {sensor}.", "error")
            
        except Exception as e:
            self.LogSys.print_and_log(f"[\u001b[31m!\u001b[0m] Error checking component temperatures: {e}", "error")


    def Battery_Checker(self):
        try:
            self.LogSys.print_and_log("[\u001b[35m*\u001b[0m] Battery: ", "debug")
            
            if not hasattr(psutil, "sensors_battery"):
                self.LogSys.print_and_log("    Battery information not available on this system.", "debug")
                return
            
            battery_details = psutil.sensors_battery()
            if battery_details is None:
                self.LogSys.print_and_log("        \u001b[36m├──\u001b[0m No battery detected or system does not support battery status", "debug")
                return
            
            power_plugged = getattr(battery_details, 'power_plugged', False)
            battery_percent = getattr(battery_details, 'percent', None)
            secsleft = getattr(battery_details, 'secsleft', psutil.POWER_TIME_UNLIMITED)
            
            if power_plugged:
                self.LogSys.print_and_log("        \u001b[36m├──\u001b[0m Power Plugged ", "debug")
                self.LogSys.print_and_log("        \u001b[36m├──\u001b[0m Status: %s" % ("Charging" if battery_percent is not None and battery_percent < 100 else "Fully charged"))
            else:
                self.LogSys.print_and_log("        \u001b[36m├──\u001b[0m Power Unplugged ", "debug")
                self.LogSys.print_and_log("        \u001b[36m├──\u001b[0m Status: Discharging", "debug")
            
            if battery_percent is not None:
                self.LogSys.print_and_log("        \u001b[36m├──\u001b[0m Battery Percentage: %s%%" % round(battery_percent, 2))
            else:
                self.LogSys.print_and_log("        \u001b[36m├──\u001b[0m Battery percentage could not be retrieved", "debug")
            
            if secsleft == psutil.POWER_TIME_UNLIMITED or secsleft == psutil.POWER_TIME_UNKNOWN:
                self.LogSys.print_and_log("        \u001b[36m├──\u001b[0m Time Left: Not available", "debug")
            else:
                self.LogSys.print_and_log("        \u001b[36m├──\u001b[0m Time Left: %s seconds" % secsleft)
            
            self.LogSys.print_and_log("\n", "debug")
            
        except Exception as e:
            self.LogSys.print_and_log(f"    \u001b[36m├──\u001b[0m Error retrieving battery information: {e}", "error")


    def Fan_Checker(self):
        try:
            if not hasattr(psutil, "sensors_fans"):
                self.LogSys.print_and_log("[\u001b[31m!\u001b[0m] Fan sensor data not available on this system.", "error")
                return
    
            self.Fan_details = psutil.sensors_fans()
    
            if not self.Fan_details:
                self.LogSys.print_and_log("[\u001b[31m!\u001b[0m] No fan data detected.", "error")
                return
    
            self.LogSys.print_and_log("[\u001b[35m*\u001b[0m] Fan Status:", "debug")
    
            for fan_name, readings in self.Fan_details.items():
                self.LogSys.print_and_log(f"    \u001b[36m├──\u001b[0m Fan Controller: {fan_name}", "debug")
                if readings:
                    for fan in readings:
                        self.LogSys.print_and_log(f"        \u001b[36m├──\u001b[0m {fan.label or 'Unnamed'}: {fan.current} RPM", "debug")
                else:
                    self.LogSys.print_and_log("        \u001b[36m├──\u001b[0m No data available.", "error")
    
            self.LogSys.print_and_log("\n", "debug")
    
        except Exception as e:
            self.LogSys.print_and_log(f"[\u001b[31m!\u001b[0m] Error checking fan status: {e}", "error")


    def Brightness_checker(self):
        brightness = "N/A"
        
        if platform.system() == "Linux":
            backlight_path = "/sys/class/backlight/"
            
            try:
                if not os.path.exists(backlight_path):
                    raise FileNotFoundError("Backlight path not found")
                
                backlight_dirs = [d for d in os.listdir(backlight_path) if os.path.isdir(os.path.join(backlight_path, d))]
                
                if not backlight_dirs:
                    raise FileNotFoundError("No backlight devices found")
                
                for device in backlight_dirs:
                    brightness_file = os.path.join(backlight_path, device, "brightness")
                    max_brightness_file = os.path.join(backlight_path, device, "max_brightness")
                    
                    if os.path.exists(brightness_file) and os.path.exists(max_brightness_file):
                        try:
                            with open(brightness_file, 'r') as bf, open(max_brightness_file, 'r') as mbf:
                                brightness_value = bf.read().strip()
                                max_brightness_value = mbf.read().strip()
                                
                                if not brightness_value.isdigit() or not max_brightness_value.isdigit():
                                    raise ValueError("Brightness values are not valid integers")
                                
                                brightness = int(brightness_value) / int(max_brightness_value) * 100
                                self.LogSys.print_and_log(f"[\u001b[35m*\u001b[0m] Brightness ({device}): {brightness:.2f}%", "debug")
                        except (ValueError, PermissionError) as e:
                            self.LogSys.print_and_log(f"[\u001b[31m!\u001b[0m] Error reading brightness for {device}: {e}", "error")
                        break  
            except Exception as e:
                self.LogSys.print_and_log(f"[\u001b[31m!\u001b[0m] Error checking brightness: {e}", "error")
        else:
            self.LogSys.print_and_log(f"[\u001b[31m!\u001b[0m] Brightness checking not supported on {platform.system()}", "error")


    def Memory_Checker(self):
        try:
            memory_info = psutil.virtual_memory()
            total_memory_gb = memory_info.total / (1024 ** 3)
            used_memory_gb = memory_info.used / (1024 ** 3)
            free_memory_gb = memory_info.available / (1024 ** 3)
        
            self.LogSys.print_and_log("\n[\u001b[35m*\u001b[0m] Memory Usage:", "debug")
            self.LogSys.print_and_log(f"    \u001b[36m├──\u001b[0m Total Memory: {total_memory_gb:.2f} GB", "debug")
            self.LogSys.print_and_log(f"    \u001b[36m├──\u001b[0m Used Memory: {used_memory_gb:.2f} GB", "debug")
            self.LogSys.print_and_log(f"    \u001b[36m├──\u001b[0m Free Memory: {free_memory_gb:.2f} GB", "debug")
            self.LogSys.print_and_log(f"    \u001b[36m├──\u001b[0m Memory Usage: {memory_info.percent}%\n", "debug")
        except Exception as e:
            self.LogSys.print_and_log(f"[\u001b[31m!\u001b[0m] Error retrieving memory information: {e}", "error")
    
    
    def Disk_Checker(self, directory='/'):
        try:
            disk_info = psutil.disk_usage(directory)
            total_disk_gb = disk_info.total / (1024 ** 3)
            used_disk_gb = disk_info.used / (1024 ** 3)
            free_disk_gb = disk_info.free / (1024 ** 3)
        
            self.LogSys.print_and_log("\n[\u001b[35m*\u001b[0m] Disk Usage:", "debug")
            self.LogSys.print_and_log(f"    \u001b[36m├──\u001b[0m Total Disk: {total_disk_gb:.2f} GB", "debug")
            self.LogSys.print_and_log(f"    \u001b[36m├──\u001b[0m Used Disk: {used_disk_gb:.2f} GB", "debug")
            self.LogSys.print_and_log(f"    \u001b[36m├──\u001b[0m Free Disk: {free_disk_gb:.2f} GB", "debug")
            self.LogSys.print_and_log(f"    \u001b[36m├──\u001b[0m Disk Usage: {disk_info.percent}%\n", "debug")
        except Exception as e:
            self.LogSys.print_and_log(f"[\u001b[31m!\u001b[0m] Error retrieving disk usage: {e}", "error")
    
    
    def Network_Checker(self):
        try:
            network_info = psutil.net_io_counters()
            bytes_sent_mb = network_info.bytes_sent / (1024 ** 2)
            bytes_recv_mb = network_info.bytes_recv / (1024 ** 2)
        
            self.LogSys.print_and_log("\n[\u001b[35m*\u001b[0m] Network Usage:", "debug")
            self.LogSys.print_and_log(f"    \u001b[36m├──\u001b[0m Data Sent: {bytes_sent_mb:.2f} MB", "debug")
            self.LogSys.print_and_log(f"    \u001b[36m├──\u001b[0m Data Received: {bytes_recv_mb:.2f} MB", "debug")
            self.LogSys.print_and_log(f"    \u001b[36m├──\u001b[0m Packets Sent: {network_info.packets_sent}", "debug")
            self.LogSys.print_and_log(f"    \u001b[36m├──\u001b[0m Packets Received: {network_info.packets_recv}\n", "debug")
        except Exception as e:
            self.LogSys.print_and_log(f"[\u001b[31m!\u001b[0m] Error retrieving network information: {e}", "error")
    
    
    def OS_Info(self):
        try:
            self.LogSys.print_and_log("\n[\u001b[35m*\u001b[0m] Operating System Information:", "debug")
            self.LogSys.print_and_log(f"    \u001b[36m├──\u001b[0m System: {platform.system()}", "debug")
            self.LogSys.print_and_log(f"    \u001b[36m├──\u001b[0m Release: {platform.release()}", "debug")
            self.LogSys.print_and_log(f"    \u001b[36m├──\u001b[0m Version: {platform.version()}\n", "debug")
        except Exception as e:
            self.LogSys.print_and_log(f"[\u001b[31m!\u001b[0m] Error retrieving OS information: {e}", "error")


    def Logged_Users(self):
        try:
            users = psutil.users()
            if not users:
                self.LogSys.print_and_log("[\u001b[35m*\u001b[0m] No users are currently logged in.", "debug")
                return
            
            self.LogSys.print_and_log("\n[\u001b[35m*\u001b[0m] Logged-in Users:", "debug")
            for index, user in enumerate(users):
                start_time = datetime.datetime.fromtimestamp(user.started).strftime("%Y-%m-%d %H:%M:%S")
                
                self.LogSys.print_and_log(f"    \u001b[36m├──\u001b[0m User {index+1}: {user.name}", "debug")
                self.LogSys.print_and_log(f"    \u001b[36m│   ├──\u001b[0m Terminal: {user.terminal or 'N/A'}", "debug")
                self.LogSys.print_and_log(f"    \u001b[36m│   ├──\u001b[0m Host: {user.host if user.host.strip() else 'Local'}", "debug")
                self.LogSys.print_and_log(f"    \u001b[36m│   ├──\u001b[0m Login Time: {start_time}", "debug")
    
            self.LogSys.print_and_log("", "debug") 
            
        except Exception as e:
            self.LogSys.print_and_log(f"[\u001b[31m!\u001b[0m] Error retrieving logged-in users: {e}", "error")


    def Start_Sensor(self, continuous_monitoring=False, interval=5):
        try:
            rt_process = RealTime_Process()
            rt_process.ProcessAlert("System Monitoring Started")
            
            if continuous_monitoring:
                self.LogSys.print_and_log(f"[\u001b[35m*\u001b[0m] Starting continuous monitoring (interval: {interval} seconds). Press Ctrl+C to stop.", "debug")
                while True:
                    self._run_all_checks()
                    time.sleep(interval)
            else:
                self._run_all_checks()
                
        except KeyboardInterrupt:
            self.LogSys.print_and_log("[\u001b[35m*\u001b[0m] Continuous monitoring stopped by user.", "debug")
        except Exception as e:
            self.LogSys.print_and_log(f"[\u001b[31m!\u001b[0m] Error in Start_Sensor: {e}", "error")


    def _run_all_checks(self):
        self.Uptime()
        self.CPU_Checker()
        self.Component_Temp_Checker()
        self.Battery_Checker()
        self.Fan_Checker()
        self.Brightness_checker()
        self.Memory_Checker()
        self.Disk_Checker()
        self.Network_Checker()
        self.OS_Info()
        self.Logged_Users()














class RealTime_Process:
    def __init__(self):
        self.LogSys = Logs()
        self.LogSys.LogEngine("SysMonitor - RealTime_Process", "LogCore_SysMonitor")

    def ProcessAlert(self, script_name_alert):
        notification_title = "Information"
        notification_message = f"Script started: {script_name_alert}"
        self.send_notification(notification_title, notification_message)

    def send_notification(self, title, message):
        try:
            if platform.system() == "Linux":
                try:
                    from plyer import notification
                except ImportError:
                    self.LogSys.print_and_log(
                        f"[!] Desktop notifications unavailable "
                        f"(optional 'plyer' package not installed): {title} - {message}",
                        "warning"
                    )
                    return
                notification.notify(
                    title=title,
                    message=message,
                    timeout=10,
                )
            else:
                self.LogSys.print_and_log(f"[\u001b[31m!\u001b[0m] Unsupported operating system for notifications: {platform.system()}", "error")
        except Exception as e:
            self.LogSys.print_and_log(f"[\u001b[31m!\u001b[0m] Error sending notification: {e}", "error")
        
        notification_timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.LogSys.print_and_log(f"[\u001b[35m*\u001b[0m] Notification sent at: {notification_timestamp}", "debug")













if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="psutil-based system monitor.")
    parser.add_argument("--continuous", action="store_true",
                        help="Monitor continuously until Ctrl+C (default: single run).")
    parser.add_argument("--interval", type=int, default=5,
                        help="Seconds between checks in continuous mode (default: 5).")
    args = parser.parse_args()

    sensor = Sensor()
    sensor.Start_Sensor(continuous_monitoring=args.continuous, interval=args.interval)