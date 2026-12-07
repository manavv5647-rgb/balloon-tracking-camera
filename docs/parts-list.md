# Parts list

Prices are rough US prices; check your local electronics shop or online
marketplace. You already have the Arduino Uno.

| # | Part | What to search for | Approx. price | Notes |
|---|---|---|---|---|
| 1 | Pan-tilt bracket | "2 DOF metal pan tilt servo bracket" | $6–12 | Aluminium bracket for **standard-size** servos. Many kits include 2 servos. |
| 2 | 2 servos | "MG996R servo" (x2) | $8–14 for two | Metal gears, standard size. Skip if your bracket kit includes them. For smoother motion, "DS3218MG" is a good upgrade (~$15 each). |
| 3 | USB webcam | any "USB webcam 1080p" | $15–30 | Light (under 100 g), USB plug-and-play. A wide view (70–80°) is best. One with a tripod screw hole underneath is easiest to mount. |
| 4 | Servo power supply | "5V 4A power adapter" or "6V 3A power adapter" | $8–12 | Must give **at least 3 A**. 6 V gives the servos a bit more strength. |
| 5 | DC jack adapter | "female DC barrel jack to screw terminal" | $1–2 | Lets you connect the adapter's plug to wires. Match the plug size (usually 5.5 x 2.1 mm). |
| 6 | Emergency stop button | "22mm emergency stop button mushroom NC" | $4–8 | Red mushroom, latching (stays pressed until twisted), with an **NC** (normally closed) contact. |
| 7 | Capacitor | "1000uF 16V electrolytic capacitor" | $0.50 | Smooths the power when the servos start moving. |
| 8 | 2 resistors | "10k ohm resistor" (x2) | $0.20 | Optional: lets the program know when servo power is off. |
| 9 | Breadboard + wires | "half size breadboard" + "jumper wires male to male" | $5 | Plus a little thicker wire (20–22 AWG) for the servo power. |
| 10 | USB cable for the Uno | "USB-C to USB-B cable" | $5 | Your Mac has USB-C ports; the Uno has a USB-B socket. Must be a **data** cable. |
| 11 | Base | a piece of wood or MDF, about 20 x 20 cm | $0–3 | Heavy enough that the bracket can't tip over. Screw or bolt the bracket to it. |
| 12 | Black balloons | "black latex balloons" | $3 | Plus string, or a thin stick to hold them up. |

**Total: about $35–55** (plus the Uno you already have).

## Budget version (India, under about ₹2,000)

Rough prices from online electronics stores (Robu, Amazon.in) or a local
electronics market; they vary, so compare a few sellers. The Arduino Uno is
not included (you have it).

| Part | What to search for | Approx. ₹ |
|---|---|---|
| Pan-tilt bracket + 2 servos | "pan tilt bracket with 2 MG996R servo" (or bracket ₹200–300 + 2 x MG996R ₹250–350 each) | 700–900 |
| USB webcam | "USB webcam 720p" or "1080p" (cheapest that works on Mac) | 400–600 |
| Servo power adapter | "5V 3A adapter DC 5.5mm" (2 A is NOT enough) | 200–300 |
| DC jack adapter | "female DC jack screw terminal" | 20–30 |
| Breadboard | "400 point breadboard" | 60–80 |
| Jumper wires | "jumper wires male to male 40 pcs" | 60–80 |
| Power cut-off switch | "rocker switch 6A" or "toggle switch 6A" (a 22mm red emergency stop button is better if it fits the budget, ₹150–250) | 20–40 |
| Capacitor | "1000uF 16V capacitor" | 10–15 |
| 2 resistors | "10k resistor" | 5 |
| USB-C adapter | "USB-C to USB-A OTG adapter" (lets the Uno's normal cable plug into the Mac) | 100–150 |
| Wooden base + screws | scrap plywood about 20 x 20 cm | 0–100 |
| Black balloons | "black balloons pack" | 50–100 |
| **Total** | | **about ₹1,650–2,300** |

To stay under ₹2,000: borrow a USB webcam if you can (saves ₹400–600), use
scrap wood, and buy the bracket and servos as one kit. **Don't save money on
the 5V 3A adapter or the cut-off switch**: servos powered from the Arduino
make it restart, and the switch is your emergency stop.

## Tools you'll need

- Small Phillips screwdriver
- Zip ties or strong double-sided tape (to hold the webcam and tidy wires)
- Optional: wire stripper, soldering iron (the e-stop button usually has screw terminals, so soldering isn't required)

## Choosing parts

- **Servo size:** the bracket and servos must match. "Standard size" brackets
  fit MG996R, DS3218 and similar (about 40 x 20 x 40 mm). The tiny SG90
  servos are too weak for a webcam.
- **Webcam weight:** lighter is better. Remove the webcam's clip-on stand if it
  comes off easily.
- **Power supply:** a phone charger is **not** enough. Two MG996R servos can
  draw over 2 A together when they start moving.
