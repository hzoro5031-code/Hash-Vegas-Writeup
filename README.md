# Hash Vegas Writeup

**Platform:** niteCTF · **Category:** Cryptography · **Points:** —

## Idea

Hash Vegas is a tiny casino (`chall.py`) with three games that all share
Python's `random` module (Mersenne Twister):

1. **Slot machine** — each spin reveals two 32-bit outcomes as symbols.
2. **Roulette** — each round reveals a 256-bit number.
3. **Lottery** — buying a ticket may print a voucher:
   `hash(secret || username|amount)[:20]` using one of
   `sha256` / `sha3_224` / `sha1`, chosen from a shuffled list.

You win the flag when your balance reaches `$1,000,000,000`. The intended
path is:

1. Collect 624 consecutive MT19937 outputs from the slot machine (56 spins
   × 2 outcomes = 112 words) and roulette (64 rounds × 8 words = 512 words).
2. Clone the MT state with `randcrack` and simulate the lottery shuffle to
   find where `sha1` lands in the list.
3. Simulate `pay=0` tickets on the clone until the next ticket is
   predictable, then burn that many tickets on the real server.
4. Buy one paid ticket that uses `sha1`, giving you a voucher
   `H(secret || "user|amount")`.
5. Forge a new amount with a SHA-1 length extension
   (`secret` is 16 bytes hex-encoded = 32 bytes), redeem it for
   `$1,000,000,000`, and read the flag from the menu.

## Solution

Everything is automated in `solve/exploit.py` (the collection stage can
also be run standalone with `solve/collect_clone.py`):

```bash
pip install randcrack
python3 solve/exploit.py
```

> The exploit is written against a local copy of the challenge
> (`challenge/`). Point `HANDOUT` at your local copy if you rerun it.

### 1. Clone Mersenne Twister

Slot outcomes are rebuilt from the symbols (each symbol is one nibble of
the outcome), and roulette numbers are split into their eight 32-bit
words. 112 + 512 = 624 words — exactly one full MT block:

```text
slots done, words: 112
roulette done, total words: 624
clone OK
```

### 2. Predict the lottery shuffle

The lottery shuffles its 2048 hash functions on the first ticket. With the
cloned state I replay the shuffle (`predict_randbelow`) and locate `sha1`:

```text
sha1 position after shuffle: 1186
```

Then I simulate `pay=0` tickets until the clone predicts a winning ticket
(`ticket_id > 5`) whose hash index is the `sha1` slot:

```text
PLAN: burn 2628 pay=0 tickets, then buy 1 paid ticket
target ticket_id=11 hash_idx=1186 amount=3
```

### 3. Burn tickets and buy the target ticket

`pay=0` tickets still consume the same random draws, so burning the
planned number of them on the real server re-aligns it with the clone:

```text
Ticket #11: You won! $3
Voucher data:  746573747c33
Voucher code:  6490911c68c400b8545f171266ff7a771e4dc344
```

### 4. SHA-1 length extension

The voucher is `SHA1(secret || "test|3")[:20]` and `secret` is 32 bytes
(16 random bytes, hex-encoded) — a classic secret-prefix MAC. Extending
the message with `|1000000000` (pure-Python SHA-1 in the exploit):

```text
forged hash: 72b3e55c736a64d6030f6417de43448dab996fbe
forged data: b'test|3\x80\x00...|1000000000'
```

### 5. Redeem and get the flag

```text
Voucher redeemed: $1000000000
Updated balance: $1000000000

JACKPOT! Here's your flag:  test{dummy}
```

The flag above is the placeholder from the local handout copy
(`challenge/secret.py`); on the live instance menu option `6` prints the
real flag once the balance reaches one billion.

## Flag

```text
nite{...}   # printed by the live instance (see above)
```

## Solver files

All the code I used is in [`solve/`](solve/):

| File | What it does |
| --- | --- |
| `exploit.py` | Full end-to-end exploit: MT cloning, shuffle prediction, ticket burning, SHA-1 length extension, redeem |
| `collect_clone.py` | First stage only: collect the 624 MT words and compute the burn plan |

The challenge source is in [`challenge/`](challenge/) for reference.
Requirements: Python 3 + `randcrack` (see `requirements.txt`).
