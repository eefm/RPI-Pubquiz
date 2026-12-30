"""GPIO-knoppen en LED's via gpiozero. Zonder GPIO (pc) blijft alleen het
toetsenbord over; de events komen in beide gevallen in dezelfde queue."""
import queue
import time


class Hardware:
    def __init__(self, cfg, use_gpio=True):
        self.cfg = cfg
        self.q = queue.Queue()      # (tijd, "press"/"release", knop-id)
        self.buttons = []
        self.leds = []
        self.gpio = False
        self._last = None
        if use_gpio:
            try:
                from gpiozero import Button, LED
                pins = list(cfg.BUTTON_PINS) + [cfg.QUIZMASTER_PIN]
                for i, pin in enumerate(pins):
                    b = Button(pin, pull_up=cfg.PULL_UP, bounce_time=0.02)
                    b.when_pressed = self._make_cb(i, "press")
                    b.when_released = self._make_cb(i, "release")
                    self.buttons.append(b)
                self.leds = [LED(p) for p in cfg.LED_PINS]
                self.gpio = True
            except Exception as e:      # geen gpiozero of geen Pi
                print("[hardware] GPIO niet beschikbaar (%s): alleen toetsenbord." % e)
                self.buttons, self.leds = [], []

    def _make_cb(self, idx, kind):
        def cb():                       # zonder argumenten, thread-safe via queue
            self.q.put((time.monotonic(), kind, idx))
        return cb

    def push(self, kind, idx):
        """Voor toetsenbord-events."""
        self.q.put((time.monotonic(), kind, idx))

    def set_leds(self, states):
        states = tuple(bool(s) for s in states)
        if states == self._last:
            return
        self._last = states
        for led, on in zip(self.leds, states):
            led.on() if on else led.off()

    def led_test(self):
        """Even alle LED's na elkaar aan: handig om de bedrading te controleren."""
        for led in self.leds:
            led.on()
            time.sleep(0.15)
            led.off()

    def close(self):
        for d in self.buttons + self.leds:
            try:
                d.close()
            except Exception:
                pass
