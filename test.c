#include <stdio.h>
#include <stdlib.h>
#include <time.h>

int main() {
  float temperature, humidity;
  int waterLevel;

  srand(time(NULL));

  printf("=================================\n");
  printf(" SMART ENVIRONMENT MONITOR\n");
  printf("=================================\n\n");

  for (int i = 1; i <= 5; i++) {

    temperature = 20 + rand() % 16; // 20-35°C
    humidity = 40 + rand() % 51;    // 40-90%
    waterLevel = rand() % 101;      // 0-100%

    printf("Reading %d\n", i);
    printf("Temperature : %.2f °C\n", temperature);
    printf("Humidity    : %.2f %%\n", humidity);
    printf("Water Level : %d %%\n", waterLevel);

    if (temperature > 30)
      printf("ALERT: High Temperature!\n");

    if (humidity < 50)
      printf("ALERT: Low Humidity!\n");

    if (waterLevel < 30)
      printf("ALERT: Water Level Critical!\n");

    printf("----------------------------\n");
  }

  printf("\nMonitoring Completed.\n");

  return 0;
}