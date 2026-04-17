/*
 * ESP32 CSI Receiver Firmware
 * Board #2 — Station + CSI Data Extractor
 *
 * This firmware connects to the Access Point created by Board #1,
 * receives the ping packets, extracts the raw CSI data from each packet,
 * and prints it over the USB Serial port to your Mac in real-time.
 *
 * Flash this to: ESP32 Board #2 (Receiver)
 */

#include <stdio.h>
#include <string.h>
#include <math.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/event_groups.h"
#include "esp_system.h"
#include "esp_wifi.h"
#include "esp_event.h"
#include "esp_log.h"
#include "nvs_flash.h"
#include "lwip/err.h"
#include "lwip/sockets.h"

// ─── CONFIGURATION ─────────────────────────────────────────────────────────
// Must match the transmitter's values exactly
#define AP_SSID      "CSI_SENSOR_NET"
#define AP_PASSWORD  "csi12345678"
#define LISTEN_PORT  12345

// Wi-Fi event group bits
#define WIFI_CONNECTED_BIT BIT0
#define WIFI_FAIL_BIT      BIT1

static const char *TAG = "CSI_RECEIVER";
static EventGroupHandle_t s_wifi_event_group;
static int s_retry_count = 0;
#define MAX_RETRY 10

// ─── CSI CALLBACK ──────────────────────────────────────────────────────────
/*
 * This is the CORE function. It is called automatically by the ESP-IDF
 * Wi-Fi driver every time a packet is received. It receives a pointer
 * to the raw CSI data structure and prints it as comma-separated values.
 *
 * Output format (prints to Serial / USB):
 * CSI_DATA,<rssi>,<amp_sc0>,<amp_sc1>,...,<amp_sc63>
 */
static void csi_callback(void *ctx, wifi_csi_info_t *data) {
    if (!data || !data->buf) return;

    wifi_csi_info_t *csi_info = data;
    int8_t *csi_buf = csi_info->buf;
    int len = csi_info->len; // Total bytes (each subcarrier = 2 bytes: real + imaginary)

    // Print CSV header tag and RSSI
    printf("CSI_DATA,%d", csi_info->rx_ctrl.rssi);

    // Calculate amplitude for each subcarrier from raw I/Q (real, imaginary) pairs
    int num_subcarriers = len / 2;
    for (int i = 0; i < num_subcarriers && i < 64; i++) {
        int8_t real = csi_buf[2 * i];
        int8_t imag = csi_buf[2 * i + 1];
        float amplitude = sqrtf((float)(real * real) + (float)(imag * imag));
        printf(",%.2f", amplitude);
    }

    printf("\n");
    fflush(stdout); // Important: flush so Mac reads it immediately
}

// ─── CSI ENABLE ────────────────────────────────────────────────────────────
void enable_csi(void) {
    wifi_csi_config_t csi_config = {
        .lltf_en           = true,
        .htltf_en          = true,
        .stbc_htltf2_en    = true,
        .ltf_merge_en      = true,
        .channel_filter_en = true,
        .manu_scale        = false,
    };

    esp_err_t err;

    err = esp_wifi_set_csi_config(&csi_config);
    if (err != ESP_OK) {
        ESP_LOGW(TAG, "CSI config with full options failed (%s), trying minimal config...", esp_err_to_name(err));
        // Try minimal config
        memset(&csi_config, 0, sizeof(csi_config));
        csi_config.lltf_en = true;
        err = esp_wifi_set_csi_config(&csi_config);
        if (err != ESP_OK) {
            ESP_LOGE(TAG, "CSI config failed completely: %s", esp_err_to_name(err));
        }
    }

    err = esp_wifi_set_csi_rx_cb(csi_callback, NULL);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "Failed to set CSI callback: %s", esp_err_to_name(err));
        return;
    }

    err = esp_wifi_set_csi(true);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "Failed to enable CSI: %s", esp_err_to_name(err));
        return;
    }

    ESP_LOGI(TAG, "CSI extraction ENABLED — streaming to Serial");
}

// ─── WIFI EVENT HANDLER ────────────────────────────────────────────────────
static void event_handler(void *arg, esp_event_base_t event_base,
                           int32_t event_id, void *event_data) {
    if (event_base == WIFI_EVENT && event_id == WIFI_EVENT_STA_START) {
        esp_wifi_connect();
    } else if (event_base == WIFI_EVENT &&
               event_id == WIFI_EVENT_STA_DISCONNECTED) {
        if (s_retry_count < MAX_RETRY) {
            esp_wifi_connect();
            s_retry_count++;
            ESP_LOGW(TAG, "Retrying connection... (%d/%d)", s_retry_count, MAX_RETRY);
        } else {
            xEventGroupSetBits(s_wifi_event_group, WIFI_FAIL_BIT);
        }
    } else if (event_base == IP_EVENT && event_id == IP_EVENT_STA_GOT_IP) {
        ip_event_got_ip_t *event = (ip_event_got_ip_t *)event_data;
        ESP_LOGI(TAG, "Connected! IP: " IPSTR, IP2STR(&event->ip_info.ip));
        s_retry_count = 0;
        xEventGroupSetBits(s_wifi_event_group, WIFI_CONNECTED_BIT);
    }
}

// ─── WIFI INIT (STA mode) ──────────────────────────────────────────────────
void wifi_init_sta(void) {
    s_wifi_event_group = xEventGroupCreate();
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    esp_netif_create_default_wifi_sta();

    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));

    esp_event_handler_instance_t instance_any_id;
    esp_event_handler_instance_t instance_got_ip;
    ESP_ERROR_CHECK(esp_event_handler_instance_register(
        WIFI_EVENT, ESP_EVENT_ANY_ID, &event_handler, NULL, &instance_any_id));
    ESP_ERROR_CHECK(esp_event_handler_instance_register(
        IP_EVENT, IP_EVENT_STA_GOT_IP, &event_handler, NULL, &instance_got_ip));

    wifi_config_t wifi_config = {
        .sta = {
            .ssid     = AP_SSID,
            .password = AP_PASSWORD,
            .threshold.authmode = WIFI_AUTH_WPA2_PSK,
        },
    };
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_STA, &wifi_config));
    ESP_ERROR_CHECK(esp_wifi_start());

    // Wait for connection
    EventBits_t bits = xEventGroupWaitBits(s_wifi_event_group,
        WIFI_CONNECTED_BIT | WIFI_FAIL_BIT, pdFALSE, pdFALSE, portMAX_DELAY);

    if (bits & WIFI_CONNECTED_BIT) {
        ESP_LOGI(TAG, "Successfully connected to AP: %s", AP_SSID);
        enable_csi(); // Start CSI extraction immediately after connecting
    } else {
        ESP_LOGE(TAG, "Failed to connect to AP. Check transmitter is running.");
    }
}

// ─── UDP LISTEN TASK ───────────────────────────────────────────────────────
// Listens for ping packets from the transmitter.
// CSI is extracted automatically via the callback on every received packet.
void udp_listen_task(void *pvParameters) {
    struct sockaddr_in listen_addr = {
        .sin_family      = AF_INET,
        .sin_addr.s_addr = htonl(INADDR_ANY),
        .sin_port        = htons(LISTEN_PORT),
    };

    int sock = socket(AF_INET, SOCK_DGRAM, IPPROTO_IP);
    bind(sock, (struct sockaddr *)&listen_addr, sizeof(listen_addr));

    char rx_buffer[128];
    ESP_LOGI(TAG, "Listening for ping packets on port %d...", LISTEN_PORT);

    while (1) {
        struct sockaddr_in source_addr;
        socklen_t socklen = sizeof(source_addr);
        recvfrom(sock, rx_buffer, sizeof(rx_buffer) - 1, 0,
                 (struct sockaddr *)&source_addr, &socklen);
        // CSI callback fires automatically — no manual processing needed here
    }
    close(sock);
    vTaskDelete(NULL);
}

// ─── MAIN ──────────────────────────────────────────────────────────────────
void app_main(void) {
    esp_err_t ret = nvs_flash_init();
    if (ret == ESP_ERR_NVS_NO_FREE_PAGES ||
        ret == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        ESP_ERROR_CHECK(nvs_flash_init());
    }

    ESP_LOGI(TAG, "=== CSI RECEIVER STARTING ===");
    ESP_LOGI(TAG, "Connecting to AP: %s", AP_SSID);
    wifi_init_sta();

    // Start listening for packets
    xTaskCreate(udp_listen_task, "udp_listen", 4096, NULL, 5, NULL);
}
