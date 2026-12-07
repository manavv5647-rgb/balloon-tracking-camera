# Wiring

**Unplug the servo power supply while wiring.** The Arduino gets its power
from the Mac's USB cable. The servos get theirs from the separate 5–6 V
supply, through the emergency stop button.

## The big picture

```
                       USB cable (power + data)
   [ Mac ] =========================================== [ Arduino Uno ]
      |                                                  D9  D10  A0  GND
      | USB                                               |    |   |    |
   [ webcam on the tilt bracket ]                         |    |   |    |
                                                          |    |   |    |
   [ 5-6V supply ]                                        |    |   |    |
      (+) ---[ STOP BUTTON (NC) ]--- SERVO + RAIL ---+    |    |   |    |
                                         |           |    |    |   |    |
                                   [10k resistor]    |    |    |   |    |
                                         |           |    |    |   |    |
                                         +-----------|----|----|---+    |
                                         |           |    |    |        |
                                   [10k resistor]    |    |    |        |
                                         |           |    |    |        |
      (-) ------------------------- SERVO - RAIL ----+----|----|--------+
                                         |           |    |    |
                                   [1000uF cap between + and - rails]
                                                     |    |    |
                        PAN servo:  red -> + rail, brown -> - rail, orange -> D9
                        TILT servo: red -> + rail, brown -> - rail, orange -> D10
```

## Connection table

| From | To | Why |
|---|---|---|
| Supply **+** | Stop button terminal 1 (NC contact) | The button cuts servo power when pressed |
| Stop button terminal 2 | Breadboard **+ rail** (servo +) | Power to the servos |
| Supply **−** | Breadboard **− rail** (servo −) | |
| Pan servo **red** | + rail | Servo power |
| Pan servo **brown/black** | − rail | Servo ground |
| Pan servo **orange/yellow** | Arduino **D9** | Position signal |
| Tilt servo **red** | + rail | Servo power |
| Tilt servo **brown/black** | − rail | Servo ground |
| Tilt servo **orange/yellow** | Arduino **D10** | Position signal |
| Arduino **GND** | − rail | **Required:** the signal needs a shared ground |
| Capacitor **long leg (+)** | + rail | Smooths power spikes |
| Capacitor **striped side (−)** | − rail | Wrong way round can damage it |
| 10k resistor | from + rail to a free breadboard row ("middle row") | Optional power sensing |
| 10k resistor | from the middle row to − rail | Optional power sensing |
| Arduino **A0** | the middle row | Arduino measures half the servo voltage |

## Step by step

1. **Stop button.** (Using a cheap rocker or toggle switch instead? Wire it the
   same way: the supply's **+** wire goes to one terminal, the breadboard's
   + rail to the other. "Off" cuts the servo power.) Unscrew the contact block and find the terminals marked
   **NC** (normally closed, often "1" and "2"). Check with a multimeter if you
   have one: the two NC terminals should connect when the button is up and
   disconnect when it's pressed. Connect the supply's **+** wire to one NC
   terminal and a wire to the breadboard's + rail from the other.
2. **Ground.** Connect the supply's **−** to the breadboard's − rail.
3. **Capacitor.** Push it into the rails: long leg to +, striped side to −.
4. **Servos.** Plug each servo's 3 wires into the breadboard (use male-to-male
   jumpers): red to +, brown to −, and the orange signal wire to its own row.
   Run a jumper from the pan signal row to **D9** and from the tilt signal row
   to **D10**.
5. **Shared ground.** Run a jumper from any Arduino **GND** pin to the − rail.
6. **Power sensing (optional).** Put one 10k resistor from the + rail to a free
   row, the other from that row to the − rail, and a jumper from that row to
   **A0**. If you skip this, set `USE_POWER_SENSE = false` in the `.ino` file.
7. **Double-check** that nothing goes to the Arduino's **5V** pin. The servos'
   red wires go **only** to the + rail.
8. Plug the Arduino into the Mac, then plug in the servo supply.

## Which servo is which

- **Pan** = the bottom servo, turns the camera left and right.
- **Tilt** = the top servo, tilts the camera up and down.

If they're swapped, either swap the D9 and D10 wires or swap the two orange
wires on the breadboard.

## Why each rule matters

- **Separate servo supply:** servos draw large current spikes when they start
  moving. Through the Arduino, that makes it restart or burns out its regulator.
- **Shared ground:** the servo reads the signal relative to its own ground. With
  no shared ground the servos twitch randomly.
- **Stop button on the supply wire:** it removes power from the motors directly,
  so it works even if the software freezes.
