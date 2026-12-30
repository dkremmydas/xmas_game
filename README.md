# Treasure hunt

A treasure hunt for the house. Players scan a QR code with their phones, a voice reads them a riddle, and they
search for a hidden code. The right code opens the next page. A wrong one gets a spooky answer.

You need a Windows computer with [Python](https://www.python.org/downloads/) 3.10 or newer, and phones on the
same Wi-Fi. The first start needs internet.

## Create a game

All the content goes in the `game/` folder. Edit the text files with Notepad.

**1. Plan it.** Choose the hiding places and a code for each one. Work backwards from the treasure: the text of
each page leads to the place where that page's code is hidden.

| Page | The text leads to | Code hidden there |
|---|---|---|
| 1 | the fridge | ΧΙΟΝΑΝΘΡΩΠΟΣ |
| 2 | the pillow | 1225 |
| 3 | the treasure | none, this is the last page |

**2. Write the texts** in `game/stages/`: `1.txt`, `2.txt`, `3.txt` and so on, one file per page. The highest
number is the last page, which says where the treasure is. `0.txt` is an optional welcome, read on the
start page. Phones block sound until the first tap, so players first see **Πατήστε εδώ**; then the text appears and is read.

**3. Add the pictures** next to the texts, with the same numbers: `0.jpg`, `1.jpg`, `2.jpg` and so on. They fill
the screen, so upright photos look best. A page without a picture gets a plain background.

**4. Write the codes** in `game/codes.txt`, one line per page. The last page needs none.

```
1 = ΧΙΟΝΑΝΘΡΩΠΟΣ
2 = 1225
```

Players can ignore capitals, accents and spaces.

**5. Write the spooky messages** in `game/wrong.txt`, one per line. The game picks one at random.

**6. Set the title and voices** in `game/settings.json` (see [Voices](#voices)).

**7. Start the game:** double-click `start.bat`. The first time, creating the voices can take a few minutes. Players see
a waiting page until they are ready, then the game opens by itself.

**8. Test it, then hide the codes.** Play it through on a phone with the sound on. Write each code on paper and
hide it in its place. To clear your test, press **Αρχική**, then **Από την αρχή**.

To make the game longer later, add the next number (`4.txt`, `4.jpg`) and give the page before it a code.

## Play

1. Double-click `start.bat`. If Windows asks about the firewall, allow access for the type of network you are on
   (private or public).
2. A page with the QR code opens. Players scan it.
3. Keep the black window open while you play. Closing it stops the game.

Each phone keeps its own progress.

## Voices

Each time the game starts, it draws a random narrator from `voices` for every page. All phones hear the same one.
All narrators are used before any repeats.

Each voice in `settings.json` has:

| Setting | Meaning |
|---|---|
| `voice` | Which voice. Run `.\start.bat voices` in a terminal for the full list |
| `rate` | Speed: `-25%` is slower, `+20%` is faster |
| `pitch` | `-35Hz` is deeper, `+30Hz` is higher |
| `echo` | `0%` is none, `45%` is strong |

Always write the `+` or `-` in `rate` and `pitch`. For Greek, use the `el-GR` voices or ones with `Multilingual`
in the name.

**Use your own voice:** save a recording with the page's number, such as `game/stages/1.mp3`. It replaces the
narrator on that page. Keep the `.txt` file, as its text is still shown. For the spooky messages, `game/wrong-1.mp3`
replaces line 1 of `wrong.txt`, `wrong-2.mp3` line 2, and so on. `.m4a` and `.wav` also work.

**Restart the game after changing texts or voices**, so the new audio is ready before you play. The voices come
from Microsoft's online service, so your texts are sent there. Once they are ready, the game needs no internet.

## If something goes wrong

- **A phone cannot open the page:** check that it is on the same Wi-Fi, not a guest network or mobile data.
- **The QR code shows the wrong address** (for example with a VPN): run `.\start.bat 192.168.1.20` with the right one.
- **No sound:** turn up the volume and press **Ξανά**.
- **A page does not accept its code:** check that `codes.txt` has a line for it, with the number and `=`.
