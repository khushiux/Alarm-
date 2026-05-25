"""
Advanced Alarm Clock with Real Sound, Smart Snooze, and Persistence
"""

import json
import os
import threading
import time
from datetime import datetime, timedelta
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import List, Optional
import winsound


class AlarmTone(Enum):
    BEEP = "Beep"
    CHIME = "Chime"
    BELL = "Bell"
    BUZZER = "Buzzer"
    DIGITAL = "Digital"
    ALARM = "Alarm"


class SnoozeMode(Enum):
    FIXED = "Fixed"
    PROGRESSIVE = "Progressive"
    SMART = "Smart"


@dataclass
class SnoozeConfig:
    """Configuration for snooze behavior"""
    mode: SnoozeMode = SnoozeMode.FIXED
    duration: int = 5  # minutes
    max_snoozes: int = 5
    progressive_increase: int = 2  # minutes to increase per snooze
    current_snoozes: int = 0


@dataclass
class Alarm:
    hour: int
    minute: int
    am_pm: str
    label: str
    tone: AlarmTone
    enabled: bool = True
    repeat_days: List[str] = field(default_factory=list)  # ["Mon", "Tue", etc.]
    snooze_until: Optional[datetime] = None
    snooze_config: SnoozeConfig = field(default_factory=SnoozeConfig)
    created_at: datetime = field(default_factory=datetime.now)

    def to_dict(self):
        """Convert to dictionary for JSON serialization"""
        data = asdict(self)
        data['tone'] = self.tone.value
        data['snooze_config']['mode'] = self.snooze_config.mode.value
        data['snooze_until'] = self.snooze_until.isoformat() if self.snooze_until else None
        data['created_at'] = self.created_at.isoformat()
        return data

    @staticmethod
    def from_dict(data):
        """Create Alarm from dictionary"""
        data['tone'] = AlarmTone[data['tone']]
        data['snooze_config']['mode'] = SnoozeMode[data['snooze_config']['mode']]
        data['snooze_until'] = datetime.fromisoformat(data['snooze_until']) if data['snooze_until'] else None
        data['created_at'] = datetime.fromisoformat(data['created_at'])
        data['snooze_config'] = SnoozeConfig(**data['snooze_config'])
        return Alarm(**data)


class AudioPlayer:
    """Play real sound with intensity control"""

    @staticmethod
    def play_tone(tone, duration=2, intensity=1.0):
        """
        Play alarm tone with specified duration and intensity
        
        Args:
            tone: AlarmTone enum value
            duration: Duration in seconds (default 2 seconds)
            intensity: Volume intensity multiplier (0.5 to 2.0)
        """
        frequency_map = {
            AlarmTone.BEEP: 1000,
            AlarmTone.CHIME: 1200,
            AlarmTone.BELL: 800,
            AlarmTone.BUZZER: 600,
            AlarmTone.DIGITAL: 1500,
            AlarmTone.ALARM: 2000,
        }

        frequency = int(frequency_map.get(tone, 1000) * intensity)
        frequency = max(37, min(32767, frequency))  # winsound freq range

        try:
            winsound.Beep(frequency, int(duration * 1000))
        except Exception as e:
            print(f"❌ Error playing sound: {e}")

    @staticmethod
    def play_alarm_sequence(tone, snooze_count=0):
        """Play progressive alarm sequence based on snooze count"""
        print(f"\n🔔 Playing {tone.value} sound...")
        
        # Increase intensity with each snooze
        intensity = 1.0 + (snooze_count * 0.2)
        intensity = min(2.0, intensity)
        
        for i in range(3):
            AudioPlayer.play_tone(tone, duration=0.8, intensity=intensity)
            time.sleep(0.3)


class AlarmClock:

    def __init__(self, data_file="alarms.json"):
        self.alarms = []
        self.running = False
        self.alarm_playing = False
        self.current_alarm_idx = None
        self.data_file = data_file
        self.snooze_count = {}  # Track snooze count per alarm
        self.load_alarms()

    def save_alarms(self):
        """Save alarms to JSON file"""
        try:
            data = [alarm.to_dict() for alarm in self.alarms]
            with open(self.data_file, 'w') as f:
                json.dump(data, f, indent=4)
            print(f"✅ Alarms saved to {self.data_file}")
        except Exception as e:
            print(f"❌ Error saving alarms: {e}")

    def load_alarms(self):
        """Load alarms from JSON file"""
        try:
            if os.path.exists(self.data_file):
                with open(self.data_file, 'r') as f:
                    data = json.load(f)
                    self.alarms = [Alarm.from_dict(item) for item in data]
                print(f"✅ Loaded {len(self.alarms)} alarm(s) from {self.data_file}")
            else:
                print(f"📭 No saved alarms found. Starting fresh.")
        except Exception as e:
            print(f"❌ Error loading alarms: {e}")

    def add_alarm(self):
        """Add a new alarm with advanced options"""
        try:
            print("\n===== Add Alarm =====")

            hour = int(input("Enter hour (1-12): "))
            if hour < 1 or hour > 12:
                print("❌ Hour must be between 1 and 12")
                return

            minute = int(input("Enter minute (0-59): "))
            if minute < 0 or minute > 59:
                print("❌ Minute must be between 0 and 59")
                return

            am_pm = input("Enter AM/PM: ").upper()
            if am_pm not in ["AM", "PM"]:
                print("❌ Please enter AM or PM")
                return

            label = input("Enter label: ")
            if not label:
                print("❌ Label cannot be empty")
                return

            print("\nSelect Tone:")
            tones = list(AlarmTone)
            for i, tone in enumerate(tones, start=1):
                print(f"{i}. {tone.value}")

            tone_choice = int(input("Enter choice (1-6): "))
            if tone_choice < 1 or tone_choice > len(tones):
                print("❌ Invalid tone choice")
                return

            tone = tones[tone_choice - 1]

            # Repeat days
            repeat_input = input("Enter repeat days (Mon,Tue,Wed,Thu,Fri,Sat,Sun) or leave empty for once: ").strip()
            repeat_days = [day.strip() for day in repeat_input.split(',')] if repeat_input else []

            # Snooze configuration
            print("\nSnooze Configuration:")
            print("1. Fixed (same duration each time)")
            print("2. Progressive (increases each snooze)")
            print("3. Smart (disabled after max snoozes)")
            
            snooze_mode_choice = input("Select snooze mode (1-3, default 1): ").strip() or "1"
            snooze_modes = [SnoozeMode.FIXED, SnoozeMode.PROGRESSIVE, SnoozeMode.SMART]
            snooze_mode = snooze_modes[int(snooze_mode_choice) - 1]

            snooze_duration = int(input("Snooze duration in minutes (default 5): ") or "5")
            max_snoozes = int(input("Maximum snoozes allowed (default 5): ") or "5")

            snooze_config = SnoozeConfig(
                mode=snooze_mode,
                duration=snooze_duration,
                max_snoozes=max_snoozes
            )

            alarm = Alarm(hour, minute, am_pm, label, tone, repeat_days=repeat_days, snooze_config=snooze_config)
            self.alarms.append(alarm)
            self.save_alarms()

            print("✅ Alarm Added Successfully")

        except ValueError:
            print("❌ Invalid input. Please enter correct values.")

    def list_alarms(self):
        """Display all alarms with detailed info"""
        if not self.alarms:
            print("\n📭 No alarms set")
            return

        print("\n" + "=" * 80)
        print("YOUR ALARMS".center(80))
        print("=" * 80)

        for i, alarm in enumerate(self.alarms, start=1):
            status = "✅ Enabled" if alarm.enabled else "❌ Disabled"
            repeat_info = f"Repeat: {', '.join(alarm.repeat_days)}" if alarm.repeat_days else "Repeat: Once"
            snooze_info = f"Snooze: {alarm.snooze_config.mode.value} ({alarm.snooze_config.duration}min, max {alarm.snooze_config.max_snoozes}x)"
            
            snoozed_until = ""
            if alarm.snooze_until:
                snooze_time = alarm.snooze_until.strftime("%I:%M %p")
                snoozed_until = f"\n   😴 Snoozed until {snooze_time}"

            print(f"\n{i}. {alarm.hour:02d}:{alarm.minute:02d} {alarm.am_pm} | {alarm.label}")
            print(f"   Tone: {alarm.tone.value} | {status}")
            print(f"   {repeat_info}")
            print(f"   {snooze_info}{snoozed_until}")

        print("\n" + "=" * 80)

    def delete_alarm(self):
        """Delete an alarm"""
        if not self.alarms:
            print("\n📭 No alarms to delete")
            return

        self.list_alarms()
        
        try:
            alarm_num = int(input("\nEnter alarm number to delete: "))
            if 1 <= alarm_num <= len(self.alarms):
                deleted = self.alarms.pop(alarm_num - 1)
                self.save_alarms()
                print(f"✅ Deleted alarm: {deleted.label}")
            else:
                print("❌ Invalid alarm number")
        except ValueError:
            print("❌ Please enter a valid number")

    def toggle_alarm(self):
        """Enable/Disable an alarm"""
        if not self.alarms:
            print("\n📭 No alarms to toggle")
            return

        self.list_alarms()
        
        try:
            alarm_num = int(input("\nEnter alarm number to toggle: "))
            if 1 <= alarm_num <= len(self.alarms):
                self.alarms[alarm_num - 1].enabled = not self.alarms[alarm_num - 1].enabled
                self.save_alarms()
                status = "enabled" if self.alarms[alarm_num - 1].enabled else "disabled"
                print(f"✅ Alarm {status}")
            else:
                print("❌ Invalid alarm number")
        except ValueError:
            print("❌ Please enter a valid number")

    def edit_alarm(self):
        """Edit an existing alarm"""
        if not self.alarms:
            print("\n📭 No alarms to edit")
            return

        self.list_alarms()
        
        try:
            alarm_num = int(input("\nEnter alarm number to edit: "))
            if 1 <= alarm_num <= len(self.alarms):
                alarm = self.alarms[alarm_num - 1]
                
                print(f"\nEditing alarm: {alarm.label}")
                new_label = input(f"New label (current: {alarm.label}): ").strip() or alarm.label
                
                snooze_duration = int(input(f"Snooze duration in minutes (current: {alarm.snooze_config.duration}): ") or str(alarm.snooze_config.duration))
                
                alarm.label = new_label
                alarm.snooze_config.duration = snooze_duration
                self.save_alarms()
                
                print("✅ Alarm updated")
            else:
                print("❌ Invalid alarm number")
        except ValueError:
            print("❌ Please enter a valid number")

    def snooze_current_alarm(self):
        """Snooze the currently playing alarm with smart logic"""
        if self.alarm_playing and self.current_alarm_idx is not None:
            alarm = self.alarms[self.current_alarm_idx]
            idx = self.current_alarm_idx
            
            # Check if max snoozes reached
            current_snoozes = self.snooze_count.get(idx, 0)
            if current_snoozes >= alarm.snooze_config.max_snoozes:
                print(f"\n⛔ Maximum snoozes ({alarm.snooze_config.max_snoozes}) reached!")
                self.alarm_playing = False
                return
            
            # Calculate snooze duration based on mode
            if alarm.snooze_config.mode == SnoozeMode.FIXED:
                snooze_duration = alarm.snooze_config.duration
            elif alarm.snooze_config.mode == SnoozeMode.PROGRESSIVE:
                snooze_duration = alarm.snooze_config.duration + (current_snoozes * alarm.snooze_config.progressive_increase)
            else:  # SMART
                snooze_duration = alarm.snooze_config.duration
            
            snooze_until = datetime.now() + timedelta(minutes=snooze_duration)
            alarm.snooze_until = snooze_until
            
            # Increment snooze counter
            self.snooze_count[idx] = current_snoozes + 1
            
            self.alarm_playing = False
            snooze_time_str = snooze_until.strftime("%I:%M %p")
            snooze_count_info = f" ({self.snooze_count[idx]}/{alarm.snooze_config.max_snoozes})"
            
            print(f"\n😴 Alarm snoozed for {snooze_duration} minutes{snooze_count_info}")
            print(f"⏰ Will ring again at {snooze_time_str}")
            self.save_alarms()
        else:
            print("\n📭 No alarm is currently playing")

    def check_alarms(self):
        """Check alarms in background thread with day-of-week support"""
        last_triggered = {}

        while self.running:
            try:
                now = datetime.now()

                current_hour = int(now.strftime("%I"))
                current_minute = int(now.strftime("%M"))
                current_am_pm = now.strftime("%p")
                current_second = int(now.strftime("%S"))
                current_day = now.strftime("%a")

                for idx, alarm in enumerate(self.alarms):
                    # Skip if alarm is disabled
                    if not alarm.enabled:
                        continue
                    
                    # Check repeat days
                    if alarm.repeat_days and current_day not in alarm.repeat_days:
                        continue
                    
                    # Check if alarm is in snooze mode
                    if alarm.snooze_until and now < alarm.snooze_until:
                        continue
                    
                    # Clear snooze if time has passed
                    if alarm.snooze_until and now >= alarm.snooze_until:
                        alarm.snooze_until = None

                    # Check if this alarm should trigger
                    if (
                        current_hour == alarm.hour
                        and current_minute == alarm.minute
                        and current_am_pm == alarm.am_pm
                        and current_second < 2
                    ):
                        alarm_key = f"{idx}_{now.date()}_{current_hour}_{current_minute}_{current_am_pm}"
                        
                        if alarm_key not in last_triggered:
                            last_triggered[alarm_key] = True
                            self.current_alarm_idx = idx
                            self.snooze_count[idx] = 0  # Reset snooze counter
                            self.trigger_alarm(alarm)

                time.sleep(1)

            except Exception as e:
                print(f"❌ Error in alarm check: {e}")
                time.sleep(1)

    def trigger_alarm(self, alarm):
        """Trigger an alarm with interactive options"""
        self.alarm_playing = True

        print("\n" + "=" * 60)
        print(f"⏰ ALARM: {alarm.label}".center(60))
        print("=" * 60)
        print("Options:")
        print("  Press Enter to stop")
        print("  Type 'snooze' or 's' to snooze")
        print("  Type 'test' to test tone only")
        print("=" * 60)

        # Play alarm in loop
        beep_count = 0
        while self.alarm_playing and beep_count < 15:
            try:
                AudioPlayer.play_alarm_sequence(alarm.tone, self.snooze_count.get(self.current_alarm_idx, 0))
                beep_count += 1
                time.sleep(0.5)
            except KeyboardInterrupt:
                break

        if self.alarm_playing:
            alarm.enabled = False
            if not alarm.repeat_days:  # Only disable if not repeating
                pass
            else:
                alarm.enabled = True  # Re-enable for recurring alarms
        
        self.alarm_playing = False
        print("\n✅ Alarm stopped")
        self.save_alarms()

    def stop_current_alarm(self):
        """Stop the currently playing alarm"""
        if self.alarm_playing:
            self.alarm_playing = False
            print("\n⛔ Current alarm stopped")
        else:
            print("\n📭 No alarm is currently playing")

    def test_alarm(self):
        """Test an alarm tone"""
        if not self.alarms:
            print("\n📭 No alarms to test")
            return

        self.list_alarms()
        
        try:
            alarm_num = int(input("\nEnter alarm number to test: "))
            if 1 <= alarm_num <= len(self.alarms):
                alarm = self.alarms[alarm_num - 1]
                print(f"\n🔊 Testing {alarm.tone.value} tone...")
                for i in range(3):
                    AudioPlayer.play_alarm_sequence(alarm.tone)
                    time.sleep(0.3)
                print("✅ Test complete")
            else:
                print("❌ Invalid alarm number")
        except ValueError:
            print("❌ Please enter a valid number")

    def start_alarm_clock(self):
        """Start the alarm clock"""
        if not self.running:
            self.running = True
            thread = threading.Thread(target=self.check_alarms, daemon=True)
            thread.start()
            print("✅ Alarm Clock Started")
        else:
            print("⚠️ Alarm Clock is already running")

    def stop_alarm_clock(self):
        """Stop the alarm clock"""
        self.running = False
        print("⛔ Alarm Clock Stopped")

    def show_menu(self):
        """Display main menu"""
        print("\n" + "=" * 60)
        print("🕐 ADVANCED ALARM CLOCK".center(60))
        print("=" * 60)

        current_time = datetime.now().strftime("%I:%M:%S %p")
        print(f"Current Time: {current_time}")

        status = "🟢 Running" if self.running else "🔴 Stopped"
        print(f"Status: {status} | Alarms: {len(self.alarms)}")

        print("\n1.  Add Alarm")
        print("2.  List Alarms")
        print("3.  Edit Alarm")
        print("4.  Delete Alarm")
        print("5.  Toggle Alarm (Enable/Disable)")
        print("6.  Test Alarm Tone")
        print("7.  Start Alarm Clock")
        print("8.  Stop Alarm Clock")
        print("9.  Stop Current Alarm")
        print("10. Snooze Current Alarm")
        print("11. Exit")

    def run(self):
        """Main application loop"""
        print("🕐 Welcome to Advanced Alarm Clock!")
        print("💾 Alarms are automatically saved\n")

        while True:
            try:
                self.show_menu()
                choice = input("\nEnter choice (1-11): ")

                if choice == "1":
                    self.add_alarm()
                elif choice == "2":
                    self.list_alarms()
                elif choice == "3":
                    self.edit_alarm()
                elif choice == "4":
                    self.delete_alarm()
                elif choice == "5":
                    self.toggle_alarm()
                elif choice == "6":
                    self.test_alarm()
                elif choice == "7":
                    self.start_alarm_clock()
                elif choice == "8":
                    self.stop_alarm_clock()
                elif choice == "9":
                    self.stop_current_alarm()
                elif choice == "10":
                    self.snooze_current_alarm()
                elif choice == "11":
                    self.stop_alarm_clock()
                    print("👋 Thank you for using Advanced Alarm Clock. Goodbye!")
                    break
                else:
                    print("❌ Invalid Choice. Please enter 1-11")

            except KeyboardInterrupt:
                print("\n\n👋 Alarm Clock shutting down...")
                self.stop_alarm_clock()
                break
            except Exception as e:
                print(f"❌ An error occurred: {e}")


def main():
    """Entry point"""
    app = AlarmClock()
    app.run()


if __name__ == "__main__":
    main()