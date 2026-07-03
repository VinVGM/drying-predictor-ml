#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <PubSubClient.h>
#include "DHT.h"
#include <time.h>
#include "esp_wifi.h"
#include "esp_eap_client.h"
#define MQTT_MAX_PACKET_SIZE 512
#define LED_PIN 2


// ================= WIFI CONFIG =================

// ---- Primary (Enterprise WiFi) ----
const char* WIFI1_SSID = "YOUR_WIFI1_SSID";
const char* WIFI1_USER = "YOUR_WIFI1_USERNAME";
const char* WIFI1_PASS = "YOUR_WIFI1_PASSWORD";

// ---- Secondary (Hotspot) ----
const char* WIFI2_SSID = "YOUR_WIFI2_SSID";
const char* WIFI2_PASS = "YOUR_WIFI2_PASSWORD";

// ---------- SESSION TRACKING ----------
// unsigned long sessionStartTs = 0;      // unix time (seconds)
// unsigned long sessionId = 0;           // we’ll use sessionStartTs as session id
// bool prevDryState = false;             // to detect transitions


// ================= AWS CONFIG =================

const char* AWS_ENDPOINT = "YOUR_AWS_IOT_ENDPOINT";
const int AWS_PORT = 8883;

static const char AWS_ROOT_CA[] PROGMEM = R"EOF(
)EOF";

static const char DEVICE_CERT[] PROGMEM = R"EOF(

)EOF";

static const char DEVICE_PRIVATE_KEY[] PROGMEM = R"EOF(
)EOF";


// ================= SENSOR CONFIG =================

#define DHTPIN 4
#define DHTTYPE DHT22
#define RAIN_SENSOR_PIN 34

// Publish base interval (1 minute)
const unsigned long PUBLISH_INTERVAL_MS = 60000;

// Dry detection thresholds (your sensor: dry ≈ 4095)
const int DRY_THRESHOLD_HIGH = 4000;   // >= this => dry candidate
const int WET_THRESHOLD_LOW  = 3900;   // <= this => wet candidate (hysteresis)

// Noise filtering / confirmation
const int REQUIRED_CONSECUTIVE = 3;                      // 3 consecutive readings
const unsigned long DRY_CONFIRM_MS = 10UL * 60UL * 1000UL; // 10 minutes stable to become DRY

// While DRY, optionally send heartbeat
const unsigned long DRY_HEARTBEAT_MS = 30UL * 60UL * 1000UL; // 30 minutes
const bool ENABLE_DRY_HEARTBEAT = true;

// ================= SESSION TRACKING =================
unsigned long sessionStartTs = 0;   // unix time (seconds)
unsigned long sessionId = 0;        // use sessionStartTs as session_id
bool prevDryState = false;          // for DRY->WET transition

// =================================================

WiFiClientSecure net;
PubSubClient client(net);
DHT dht(DHTPIN, DHTTYPE);

// Timers
unsigned long lastPublish = 0;
unsigned long lastDryHeartbeat = 0;

// Dry/Wet state machine
bool isDryState = false;          // true => stable dry
unsigned long dryCandidateStart = 0;

// Debounce counters
int dryCount = 0;
int wetCount = 0;

// ================= WIFI FUNCTIONS =================

bool connectEnterprise() {
  Serial.println("[WiFi] Connecting Enterprise...");

  WiFi.disconnect(true);
  WiFi.mode(WIFI_STA);
  delay(300);

  esp_eap_client_set_identity((uint8_t *)WIFI1_USER, strlen(WIFI1_USER));
  esp_eap_client_set_username((uint8_t *)WIFI1_USER, strlen(WIFI1_USER));
  esp_eap_client_set_password((uint8_t *)WIFI1_PASS, strlen(WIFI1_PASS));
  esp_wifi_sta_enterprise_enable();

  WiFi.begin(WIFI1_SSID);

  int timeout = 0;
  while (WiFi.status() != WL_CONNECTED && timeout < 30) {
    delay(500);
    Serial.print(".");
    timeout++;
  }
  Serial.println();

  if (WiFi.status() == WL_CONNECTED) {
    Serial.print("[WiFi] Enterprise connected. IP: ");
    Serial.println(WiFi.localIP());
    return true;
  }

  Serial.print("[WiFi] Enterprise failed. status=");
  Serial.println(WiFi.status());
  return false;
}

bool connectNormalWiFi() {
  Serial.println("[WiFi] Connecting Hotspot...");

  WiFi.disconnect(true);
  WiFi.mode(WIFI_STA);
  delay(1000);

  WiFi.begin(WIFI2_SSID, WIFI2_PASS);

  int timeout = 0;
  while (WiFi.status() != WL_CONNECTED && timeout < 40) {
    delay(500);
    Serial.print(".");
    timeout++;
  }
  Serial.println();

  if (WiFi.status() == WL_CONNECTED) {
    Serial.print("[WiFi] Hotspot connected. IP: ");
    Serial.println(WiFi.localIP());
    return true;
  }

  Serial.print("[WiFi] Hotspot failed. status=");
  Serial.println(WiFi.status());
  return false;
}

bool connectWiFi() {

  Serial.println("[WiFi] Trying secondary (Hotspot)...");
  if (connectNormalWiFi()) return true;
  
  Serial.println("[WiFi] Trying primary (Enterprise)...");
  if (connectEnterprise()) return true;

  

  Serial.println("[WiFi] Both networks failed ❌");
  return false;
}

// ================= NTP =================

bool setupTime() {
  Serial.println("[Time] Syncing NTP...");
  configTime(19800, 0, "pool.ntp.org"); // IST

  int timeout = 0;
  while (time(nullptr) < 100000 && timeout < 20) {
    delay(500);
    Serial.print(".");
    timeout++;
  }
  Serial.println();

  bool ok = (time(nullptr) > 100000);
  Serial.println(ok ? "[Time] NTP OK ✅" : "[Time] NTP Failed ❌");
  return ok;
}

// ================= AWS =================

bool connectAWS() {
  Serial.println("[AWS] Setting certificates...");
  net.setCACert(AWS_ROOT_CA);
  net.setCertificate(DEVICE_CERT);
  net.setPrivateKey(DEVICE_PRIVATE_KEY);

  client.setServer(AWS_ENDPOINT, AWS_PORT);

  Serial.println("[AWS] Connecting MQTT...");
  int timeout = 0;
  while (!client.connected() && timeout < 10) {
    Serial.print("[AWS] Attempt ");
    Serial.println(timeout + 1);

    if (client.connect("esp32_indoor_drying_data_collection")) {
      Serial.println("[AWS] Connected ✅");
      return true;
    }

    Serial.print("[AWS] Failed rc=");
    Serial.println(client.state());
    delay(2000);
    timeout++;
  }

  Serial.println("[AWS] Connection Failed ❌");
  return false;
}

// ================= SENSOR READ =================

int readWetness() {
  int sum = 0;
  for (int i = 0; i < 10; i++) {
    sum += analogRead(RAIN_SENSOR_PIN);
    delay(5);
  }
  return sum / 10;
}

// ================= DRY STATE UPDATE =================

void updateDryState(int wetness) {
  const unsigned long nowMs = millis();

  bool dryCandidate = (wetness >= DRY_THRESHOLD_HIGH);
  bool wetCandidate = (wetness <= WET_THRESHOLD_LOW);

  // In between band: hold state to avoid flapping
  if (!dryCandidate && !wetCandidate) {
    Serial.println("[STATE] In hysteresis band, holding state.");
    return;
  }

  if (dryCandidate) {
    dryCount++;
    wetCount = 0;

    if (dryCount >= REQUIRED_CONSECUTIVE) {
      if (dryCandidateStart == 0) dryCandidateStart = nowMs;

      unsigned long stableFor = nowMs - dryCandidateStart;
      Serial.print("[STATE] Dry candidate stable ms: ");
      Serial.println(stableFor);

      if (!isDryState && stableFor >= DRY_CONFIRM_MS) {
        isDryState = true;
        Serial.println("[STATE] Entered DRY state 🌞");
        lastDryHeartbeat = 0;
      }
    }
  }

  if (wetCandidate) {
    wetCount++;
    dryCount = 0;
    dryCandidateStart = 0;

    if (wetCount >= REQUIRED_CONSECUTIVE) {
      if (isDryState) Serial.println("[STATE] Entered WET state 🌧");
      isDryState = false;
    }
  }
}

String getISOTime(time_t now) {
  struct tm timeinfo;
  localtime_r(&now, &timeinfo);

  char buffer[25];
  sprintf(buffer, "%04d-%02d-%02dT%02d:%02d:%02d",
          timeinfo.tm_year + 1900,
          timeinfo.tm_mon + 1,
          timeinfo.tm_mday,
          timeinfo.tm_hour,
          timeinfo.tm_min,
          timeinfo.tm_sec);

  return String(buffer);
}

// ================= PUBLISH =================

bool publishPayload(const String& payload) {
  Serial.println("[MQTT] Publishing payload:");
  Serial.println(payload);

  bool ok = client.publish("indoor/drying/data", payload.c_str());
  if (ok) {
    Serial.println("[MQTT] Published ✅");
  } else {
    Serial.print("[MQTT] Publish failed ❌ state=");
    Serial.println(client.state());
  }
  return ok;
}

void publishData(bool force = false) {
  Serial.println("\n--- Tick ---");

  float temperature = dht.readTemperature();
  float humidity = dht.readHumidity();
  int wetness = readWetness();

  Serial.print("[SENSOR] Wetness: ");
  Serial.println(wetness);

  updateDryState(wetness);

  time_t now = time(nullptr);

  // Ensure session initialized (so session_id is never 0)
  if (sessionId == 0) {
    sessionStartTs = (unsigned long)now;
    sessionId = sessionStartTs;
    Serial.print("[SESSION] Initialized session_id=");
    Serial.println(sessionId);
  }

  // New session begins on stable transition DRY -> WET
  if (prevDryState == true && isDryState == false) {
    sessionStartTs = (unsigned long)now;
    sessionId = sessionStartTs;
    Serial.print("[SESSION] New session started. session_id=");
    Serial.println(sessionId);
  }
  prevDryState = isDryState;

  // Skip publish when DRY (unless heartbeat due or forced)
  if (isDryState && !force) {
    Serial.println("[PUBLISH] DRY state -> skipping normal publish.");

    if (ENABLE_DRY_HEARTBEAT) {
      unsigned long nowMs = millis();
      if (lastDryHeartbeat == 0 || (nowMs - lastDryHeartbeat) >= DRY_HEARTBEAT_MS) {
        Serial.println("[PUBLISH] Sending DRY heartbeat...");
        lastDryHeartbeat = nowMs;
        force = true;
      } else {
        return;
      }
    } else {
      return;
    }
  }

  if (isnan(temperature) || isnan(humidity)) {
    Serial.println("[SENSOR] DHT Read Failed ❌");
    return;
  }

  long elapsedMin = -1;
  if (sessionStartTs != 0 && now >= (time_t)sessionStartTs) {
    elapsedMin = (long)((now - (time_t)sessionStartTs) / 60);
  }
  String isoTime = getISOTime(now);
  // ✅ Correct JSON (commas in right places)
  String payload = "{";
  payload += "\"device_id\":\"esp32_indoor_drying_data_collection\",";
  payload += "\"timestamp\":" + String((unsigned long)now) + ",";
  payload += "\"iso_time\":\"" + isoTime + "\",";
  payload += "\"session_id\":" + String(sessionId) + ",";
  payload += "\"elapsed_min\":" + String(elapsedMin) + ",";
  payload += "\"wetness\":" + String(wetness) + ",";
  payload += "\"temperature\":" + String(temperature, 2) + ",";
  payload += "\"humidity\":" + String(humidity, 2) + ",";
  payload += "\"state\":\"" + String(isDryState ? "DRY" : "WET") + "\"";
  payload += "}";

  publishPayload(payload);
}

// ================= SETUP =================


unsigned long lastLedToggle = 0;
bool ledState = false;
void setup() {
  Serial.begin(115200);
  delay(300);
  pinMode(LED_PIN, OUTPUT);
  digitalWrite(LED_PIN, LOW);

  client.setBufferSize(512);
  dht.begin();

  if (!connectWiFi()) return;

  WiFi.setSleep(true);
  esp_wifi_set_ps(WIFI_PS_MIN_MODEM);

  if (!setupTime()) return;
  if (!connectAWS()) return;

  // First publish immediately
  publishData(true);
  lastPublish = millis();
}

// ================= LOOP =================

void updateLEDStatus() {

  unsigned long interval;

  if (WiFi.status() != WL_CONNECTED) {
    interval = 200;   // FAST blink → WiFi not connected
  }
  else if (!client.connected()) {
    interval = 500;   // MEDIUM blink → WiFi OK but AWS not connected
  }
  else {
    interval = 1000;  // SLOW blink → Everything working
  }

  if (millis() - lastLedToggle >= interval) {
    ledState = !ledState;
    digitalWrite(LED_PIN, ledState);
    lastLedToggle = millis();
  }
}

void loop() {

  updateLEDStatus();

  static unsigned long lastWiFiAttempt = 0;
  static unsigned long lastMQTTAttempt = 0;

  // WiFi reconnect throttle
  if (WiFi.status() != WL_CONNECTED) {
    if (millis() - lastWiFiAttempt > 10000) {
      Serial.println("[WiFi] Lost. Reconnecting...");
      connectWiFi();
      lastWiFiAttempt = millis();
    }
  }

  // AWS reconnect throttle
  if (!client.connected()) {
    if (millis() - lastMQTTAttempt > 5000) {
      Serial.println("[AWS] MQTT lost. Reconnecting...");
      connectAWS();
      lastMQTTAttempt = millis();
    }
  }

  client.loop();

  if (millis() - lastPublish >= PUBLISH_INTERVAL_MS) {
    publishData(false);
    lastPublish = millis();
  }
}