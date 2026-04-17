/*
 * ESP32 CSI Transmitter Firmware
 * Board #1 — Active Access Point
 *
 * This firmware turns ESP32 #1 into a mini Wi-Fi Access Point and
 * continuously sends ping packets to ESP32 #2 every 50ms.
 * These packets are what ESP32 #2 uses to measure CSI distortions.
 *
 * Flash this to: ESP32 Board #1 (Transmitter)
 */

#include <stdio.h>
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_system.h"
#include "esp_wifi.h"
#include "esp_event.h"
#include "esp_log.h"
#include "nvs_flash.h"
#include "lwip/err.h"
#include "lwip/sockets.h"
#include "lwip/sys.h"
#include "lwip/netdb.h"
#include "lwip/dns.h"

// ─── CONFIGURATION ─────────────────────────────────────────────────────────
// This is the Wi-Fi network the two boards will share
// You can change these but both boards must use the same values
#define AP_SSID          "CSI_SENSOR_NET"
#define AP_PASSWORD      "csi12345678"
#define AP_CHANNEL       6
#define AP_MAX_CONN      4

// The IP address of ESP32 #2 (receiver) — default DHCP assigns .2
#define RECEIVER_IP      "192.168.4.2"
#define RECEIVER_PORT    12345

// How often to send a ping packet (milliseconds)
#define PING_INTERVAL_MS 50

static const char *TAG = "CSI_TRANSMITTER";

// ─── WIFI INIT ─────────────────────────────────────────────────────────────
void wifi_init_softap(void) {
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    esp_netif_create_default_wifi_ap();

    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));

    wifi_config_t wifi_config = {
        .ap = {
            .ssid           = AP_SSID,
            .ssid_len       = strlen(AP_SSID),
            .channel        = AP_CHANNEL,
            .password       = AP_PASSWORD,
            .max_connection = AP_MAX_CONN,
            .authmode       = WIFI_AUTH_WPA2_PSK,
        },
    };

    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_AP));
    ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_AP, &wifi_config));
    ESP_ERROR_CHECK(esp_wifi_start());

    ESP_LOGI(TAG, "Wi-Fi AP started. SSID: %s  Password: %s  Channel: %d",
             AP_SSID, AP_PASSWORD, AP_CHANNEL);
}

// ─── PING TASK ─────────────────────────────────────────────────────────────
// Continuously sends UDP packets to the receiver
void ping_task(void *pvParameters) {
    struct sockaddr_in dest_addr;
    dest_addr.sin_addr.s_addr = inet_addr(RECEIVER_IP);
    dest_addr.sin_family      = AF_INET;
    dest_addr.sin_port        = htons(RECEIVER_PORT);

    int sock = socket(AF_INET, SOCK_DGRAM, IPPROTO_IP);
    if (sock < 0) {
        ESP_LOGE(TAG, "Failed to create socket");
        vTaskDelete(NULL);
        return;
    }

    const char *payload = "PING";
    uint32_t packet_count = 0;

    while (1) {
        int err = sendto(sock, payload, strlen(payload), 0,
                         (struct sockaddr *)&dest_addr, sizeof(dest_addr));

        if (err < 0) {
            ESP_LOGW(TAG, "Ping send failed. Is receiver connected?");
        } else {
            if (packet_count % 100 == 0) {
                ESP_LOGI(TAG, "Ping #%lu sent to receiver", packet_count);
            }
            packet_count++;
        }

        vTaskDelay(pdMS_TO_TICKS(PING_INTERVAL_MS));
    }

    close(sock);
    vTaskDelete(NULL);
}

// ─── MAIN ──────────────────────────────────────────────────────────────────
void app_main(void) {
    // Initialize NVS (required by Wi-Fi driver)
    esp_err_t ret = nvs_flash_init();
    if (ret == ESP_ERR_NVS_NO_FREE_PAGES ||
        ret == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        ESP_ERROR_CHECK(nvs_flash_init());
    }

    ESP_LOGI(TAG, "=== CSI TRANSMITTER STARTING ===");
    wifi_init_softap();

    // Wait a moment for AP to fully start, then begin pinging
    vTaskDelay(pdMS_TO_TICKS(2000));
    xTaskCreate(ping_task, "ping_task", 4096, NULL, 5, NULL);

    ESP_LOGI(TAG, "Ping task running. Sending packets every %dms", PING_INTERVAL_MS);
}
