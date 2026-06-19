import random
import time

print("=" * 40)
print(" SMART ENVIRONMENT MONITORING SYSTEM ")
print("=" * 40)

for i in range(1, 6):
    temperature = random.uniform(20, 35)  # °C
    humidity = random.uniform(40, 90)     # %
    water_level = random.randint(0, 100)  # %

    print(f"\nReading {i}")
    print(f"Temperature : {temperature:.2f} °C")
    print(f"Humidity    : {humidity:.2f} %")
    print(f"Water Level : {water_level} %")

    if temperature > 30:
        print("⚠ ALERT: High Temperature!")

    if humidity < 50:
        print("⚠ ALERT: Low Humidity!")

    if water_level < 30:
        print("⚠ ALERT: Critical Water Level!")

    print("-" * 40)
    time.sleep(2)

print("\nMonitoring Completed.")