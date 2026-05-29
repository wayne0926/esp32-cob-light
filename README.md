# esp32-cob-light

Motion-triggered COB strip controller. ESP32 + MicroPython, wireless-only.

```
GPIO34 ──── PIR (down)
GPIO36 ──── PIR (up)
GPIO21 ──── MOSFET → COB strip
```

**Behavior:** trigger → fade in 0.8s → hold → clear 10s → fade out 1.5s

Fade curve: γ 2.2 both ways. PWM 10 kHz, 5% duty.

## Deploy

```bash
esp32 config --ip <device-ip> --password <webrepl-pass>
esp32 put main.py /main.py
esp32 run "import machine; machine.reset()"
```

WebREPL stays alive while the loop runs (`_thread`).
