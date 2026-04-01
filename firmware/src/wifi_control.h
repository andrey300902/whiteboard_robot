#pragma once

#include <Arduino.h>
#include <WiFi.h>
#include <WebSocketsServer.h>
#include <ArduinoJson.h>

// Fill in before flashing
#ifndef WIFI_SSID
#define WIFI_SSID "robomarvel"
#endif
#ifndef WIFI_PASS
#define WIFI_PASS "robomarvel"
#endif

// rosbridge port
#define ROSBRIDGE_PORT 9090

// Timeout: if no cmd_vel received for this many ms, stop motors
#define CMD_VEL_TIMEOUT_MS 500

static WebSocketsServer ws(ROSBRIDGE_PORT);

static float g_vel_left  = 0.0f;
static float g_vel_right = 0.0f;
static uint32_t g_last_cmd_ts = 0;

static void onWebSocketEvent(uint8_t num, WStype_t type, uint8_t *payload, size_t length) {
    if (type != WStype_TEXT) return;

    JsonDocument doc;
    DeserializationError err = deserializeJson(doc, payload, length);
    if (err) return;

    // rosbridge message format:
    // {"op":"publish","topic":"/cmd_vel","msg":{"linear":{"x":...},"angular":{"z":...}}}
    const char *op    = doc["op"];
    const char *topic = doc["topic"];
    if (!op || strcmp(op, "publish") != 0) return;
    if (!topic || strcmp(topic, "/cmd_vel") != 0) return;

    float linear_x  = doc["msg"]["linear"]["x"]  | 0.0f;
    float angular_z = doc["msg"]["angular"]["z"] | 0.0f;

    // Differential drive mix
    g_vel_left  = linear_x - angular_z;
    g_vel_right = linear_x + angular_z;
    g_last_cmd_ts = millis();
}

inline void wifiControlInit() {
    WiFi.mode(WIFI_STA);
    WiFi.begin(WIFI_SSID, WIFI_PASS);
    Serial.print("Connecting to WiFi");
    while (WiFi.status() != WL_CONNECTED) {
        delay(500);
        Serial.print('.');
    }
    Serial.print("\nIP: ");
    Serial.println(WiFi.localIP());

    ws.begin();
    ws.onEvent(onWebSocketEvent);
    Serial.printf("rosbridge WebSocket on ws://%s:%d\n", WiFi.localIP().toString().c_str(), ROSBRIDGE_PORT);
}

// Call in loop() — processes WebSocket, applies timeout
inline void wifiControlUpdate(float &vel_left, float &vel_right) {
    ws.loop();

    if (millis() - g_last_cmd_ts > CMD_VEL_TIMEOUT_MS) {
        g_vel_left  = 0.0f;
        g_vel_right = 0.0f;
    }

    vel_left  = g_vel_left;
    vel_right = g_vel_right;
}
