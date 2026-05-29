# main.py — COB灯带传感器控制
# GPIO21=COB(PWM/MOS), GPIO34=楼下传感器, GPIO36(VP)=楼上传感器
# 用 _thread 后台运行，WebREPL Ctrl+C 不会中断灯控循环

import _thread
import gc
import network
import time
import machine
from machine import Pin, PWM

# ==================== 配置 ====================
SSID          = "wgw"
PASSWORD      = "19711214"

COB_PIN       = 21
COB_FREQ      = 10000   # Hz
COB_DUTY_ON   = 51      # 5% (0–1023)

SENSOR_DOWN   = 34
SENSOR_UP     = 36

OFF_DELAY_SEC = 10      # 传感器清除后延迟关灯
FORCE_OFF_SEC = 300     # 强制关灯保护
DEBOUNCE_MS   = 50
LOOP_DELAY_MS = 50

# ==================== 工具 ====================

def log(msg):
    print("[%05d] %s" % (time.ticks_ms() // 1000, msg))

# ==================== 灯控循环（后台线程）====================

def light_loop():
    wdt = machine.WDT(timeout=90000)
    machine.freq(240000000)

    sensor_down = Pin(SENSOR_DOWN, Pin.IN)
    sensor_up   = Pin(SENSOR_UP,   Pin.IN)
    led         = Pin(2, Pin.OUT)
    cob         = PWM(Pin(COB_PIN), freq=COB_FREQ, duty=0)

    wlan = network.WLAN(network.STA_IF)

    light_on    = False
    clear_since = 0
    on_since    = 0

    def reconnect_wifi():
        if wlan.isconnected():
            return True
        log("WiFi lost, reconnecting...")
        wlan.active(False)
        time.sleep_ms(300)
        wlan.active(True)
        time.sleep_ms(300)
        wlan.config(pm=network.WLAN.PM_NONE)
        wlan.connect(SSID, PASSWORD)
        for _ in range(30):
            wdt.feed()
            if wlan.isconnected():
                log("WiFi OK %s" % wlan.ifconfig()[0])
                return True
            time.sleep(1)
        return False

    def read_sensors():
        d1 = sensor_down.value()
        u1 = sensor_up.value()
        time.sleep_ms(DEBOUNCE_MS)
        d2 = sensor_down.value()
        u2 = sensor_up.value()
        return (d1 if d1 == d2 else sensor_down.value(),
                u1 if u1 == u2 else sensor_up.value())

    def cob_on():
        led.on()
        steps = 60
        for i in range(steps + 1):
            t = i / steps
            cob.duty(int(COB_DUTY_ON * t ** 2.2))
            time.sleep_ms(13)
        log("COB ON  5%% 10kHz fade-in 0.8s")

    def cob_off():
        steps = 60
        for i in range(steps + 1):
            t = i / steps
            cob.duty(int(COB_DUTY_ON * (1 - t) ** 2.2))
            time.sleep_ms(25)
        led.off()
        log("COB OFF fade-out 1.5s")

    log("=== COBLight v1 (thread) ===")
    log("WiFi %s" % ("OK " + wlan.ifconfig()[0] if wlan.isconnected() else "not connected"))

    # 启动指示：板载 LED 闪一下
    led.on()
    time.sleep_ms(300)
    led.off()
    log("Monitoring...")

    while True:
        wdt.feed()

        if not wlan.isconnected():
            reconnect_wifi()

        try:
            down, up = read_sensors()
        except Exception:
            down, up = 0, 0

        triggered  = down or up
        both_clear = not down and not up
        now        = time.ticks_ms()

        if not light_on:
            if triggered:
                log("Trig! D=%d U=%d" % (down, up))
                cob_on()
                light_on    = True
                on_since    = now
                clear_since = 0
        else:
            elapsed = time.ticks_diff(now, on_since) // 1000

            if triggered:
                clear_since = 0
            elif both_clear:
                if clear_since == 0:
                    clear_since = now
                else:
                    cleared = time.ticks_diff(now, clear_since) // 1000
                    if cleared >= OFF_DELAY_SEC:
                        log("Clear %ds -> OFF" % cleared)
                        cob_off()
                        light_on    = False
                        clear_since = 0
                        on_since    = 0

            if light_on and elapsed >= FORCE_OFF_SEC:
                log("Force OFF (%ds)" % elapsed)
                cob_off()
                light_on    = False
                clear_since = 0
                on_since    = 0

        gc.collect()
        time.sleep_ms(LOOP_DELAY_MS)


# 启动后台线程 —— WebREPL 的 Ctrl+C 只影响前台，不影响此线程
_thread.start_new_thread(light_loop, ())
