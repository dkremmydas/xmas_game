# Treasure hunt

A treasure hunt for the house. Players scan a QR code with their phones, a voice reads them a riddle, and they
search for a hidden code. The text itself stays hidden until someone presses **Κείμενο**. The right code opens the next page. A wrong one gets a spooky answer.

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
start page. Phones block sound until the first tap, so players first see **Πατήστε εδώ**; then the voice starts.

For a pause, write the seconds in square brackets: `Τα δώρα σας ευρίσκονται… [3] Πίσω από την τηλεόραση!` waits three
seconds. `[0.5]` also works. The brackets are not read or shown.

**3. Add the pictures** next to the texts, with the same numbers: `0.jpg`, `1.jpg`, `2.jpg` and so on. They fill
the screen. On a phone, a wide picture glides from side to side while the voice speaks, so all of it is seen. A page without a picture gets a plain background.
`.png`, `.jpeg` and `.webp` work too. If a page has both a `.png` and a `.jpg`, the `.png` is shown.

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
hide it in its place. To clear your test, press **Reset**.

To make the game longer later, add the next number (`4.txt`, `4.jpg`), give the page before it a code, and choose a
voice for the new page in `settings.json`.

## Play

1. Double-click `start.bat`. If Windows asks about the firewall, allow access for the type of network you are on
   (private or public).
2. A page with the QR code opens. Players scan it. To print it, open `game/qr.pdf` (12 codes on an A4 page),
   which is saved at every start.
   `create_qr.bat` saves it without starting the game. If the computer gets a new network address, the printed code
   stops working. The black window tells you when that happens, so you can print it again.
3. Keep the black window open while you play. To stop the game, press Ctrl+C in it, or just close it. If Windows asks
   "Terminate batch job (Y/N)?", the game has already stopped, so either answer is fine.

Each phone keeps its own progress. Restarting the game on the computer resets it for everyone. **‹** goes back one stage. To move forward again, the code must be typed again. **Reset** starts the
game from the beginning on that phone.

## Voices

In `settings.json`, `voices` lists the narrators and `stages` says which one reads each page:

```
"stages": {
  "0": "Άντριου",
  "1": "Άβα"
}
```

Use the names from `voices`. Put a comma after every line except the last. A page that is not listed gets the first
voice. When the game starts, each page without audio is read by its narrator and saved in `game/stages/` as `1.mp3`,
`2.mp3` and so on.

**A file that exists is never overwritten**, so you can edit it in any audio program. Keep the name, and save as
`.mp3`, `.m4a` or `.wav`.

**To create a page's audio again**, for example after changing its text or the voices, delete its audio file and
restart the game.

**To create the audio again**, double-click `force_voices.bat`. The game can stay open. Type a page number to recreate
only that page, or just press Enter for all pages and spooky messages. In a terminal, `.\force_voices.bat 2` does
page 2. It uses the voices now in `settings.json`. It only creates the voices and does not start the game.

The previous files, including your own recordings, are kept as `1.mp3.bak`, `2.mp3.bak` and so on (then `.bak2`,
`.bak3`). To bring one back, delete the new `1.mp3` and rename `1.mp3.bak` to `1.mp3`.

Each voice in `settings.json` has:

| Setting | Meaning |
|---|---|
| `voice` | Which voice. Run `.\start.bat voices` in a terminal for the full list |
| `rate` | Speed: `-25%` is slower, `+20%` is faster |
| `pitch` | `-35Hz` is deeper, `+30Hz` is higher |
| `echo` | `0%` is none, `45%` is strong |

Always write the `+` or `-` in `rate` and `pitch`. For Greek, use the `el-GR` voices or ones with `Multilingual`
in the name.

**Use your own voice:** save your recording as `game/stages/1.mp3`, in place of the narrator's file. Keep the `.txt`
file, as **Κείμενο** still shows its text. If you save as `.m4a` or `.wav`, delete the `.mp3` of that page.

**Spooky messages** work the same way: line 1 of `wrong.txt` is saved as `game/wrong/1.mp3`, line 2 as `game/wrong/2.mp3`,
and so on. Add new lines at the end, so the numbers still match. If you change, remove or reorder lines, delete the
audio files of the lines that moved or changed, and restart.

The voices come from Microsoft's online service, so your texts are sent there. Once they are ready, the game needs no internet.

## If something goes wrong

- **A phone cannot open the page:** check that it is on the same Wi-Fi, not a guest network or mobile data.
- **The QR code shows the wrong address** (for example with a VPN): run `.\start.bat 192.168.1.20` with the right one.
- **No sound:** turn up the volume and press **Ξανά**.
- **A page does not accept its code:** check that `codes.txt` has a line for it, with the number and `=`.
