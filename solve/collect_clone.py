import os, re, sys, threading, subprocess, hashlib
from randcrack import RandCrack

HANDOUT = r'D:\solves\hash_vegas\handout'
sys.path.insert(0, HANDOUT)
from slotmachine import SlotMachine

SYMBOLS = SlotMachine().SYMBOLS
SYM_INDEX = {s: i for i, s in enumerate(SYMBOLS)}

# --- start local server subprocess ---
wrapper = (
    "import sys; sys.path.insert(0, r'D:\\solves\\hash_vegas\\handout'); "
    "import runpy; runpy.run_path(r'D:\\solves\\hash_vegas\\handout\\chall.py', run_name='__main__')"
)
env = dict(os.environ, PYTHONUNBUFFERED='1', PYTHONIOENCODING='utf-8', PYTHONUTF8='1')
proc = subprocess.Popen(
    [sys.executable, '-c', wrapper],
    cwd=HANDOUT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT, env=env,
)

buf = bytearray()
lock = threading.Lock()
eof = threading.Event()

def reader():
    try:
        while True:
            data = os.read(proc.stdout.fileno(), 4096)
            if not data:
                break
            with lock:
                buf.extend(data)
    except Exception:
        pass
    eof.set()

threading.Thread(target=reader, daemon=True).start()

def wait_for(substr, timeout=30):
    import time
    needle = substr.encode()
    start = time.time()
    while time.time() - start < timeout:
        with lock:
            idx = bytes(buf).find(needle)
            if idx >= 0:
                end = idx + len(needle)
                consumed = bytes(buf[:end]).decode(errors='replace')
                del buf[:end]
                return consumed
        if eof.is_set():
            break
        time.sleep(0.05)
    raise TimeoutError(f'timeout waiting for {substr!r}, buffer tail: {bytes(buf[-300:])!r}')

def send(s):
    proc.stdin.write((s + '\n').encode())
    proc.stdin.flush()

# username
wait_for('Enter your username:')
send('test')
wait_for('Enter your choice:')

words = []

# --- 56 slot spins: record outcome1, outcome2 per spin ---
for spin in range(56):
    send('1')
    chunk = wait_for('Enter your choice:')
    toks = [t for t in re.split(r'\s+', chunk) if t in SYM_INDEX]
    assert len(toks) == 16, f'spin {spin}: expected 16 symbols, got {len(toks)}: {toks}'
    for grp in range(2):
        outcome = 0
        for j in range(8):
            outcome |= SYM_INDEX[toks[grp * 8 + j]] << (4 * j)
        words.append(outcome)
    if spin % 20 == 0:
        print(f'slot spin {spin} collected, words so far: {len(words)}', flush=True)
print(f'slots done, words: {len(words)}')

# --- 64 roulette rounds: record numbers ---
for rnd in range(64):
    send('2')
    wait_for('Enter your guess:')
    send('0')
    wait_for('Enter color(R or B):')
    send('R')
    chunk = wait_for('Enter your choice:')
    m = re.search(r'number is\s+(\d+)', chunk)
    assert m, f'roulette {rnd}: no number in chunk: {chunk[-400:]!r}'
    num = int(m.group(1))
    words.extend((num >> (32 * i)) & 0xffffffff for i in range(8))
    if rnd % 20 == 0:
        print(f'roulette {rnd} collected, words so far: {len(words)}', flush=True)
print(f'roulette done, total words: {len(words)}')
assert len(words) == 624, len(words)

# exit server
try:
    send('7')
    proc.wait(timeout=10)
except Exception:
    proc.kill()

# --- clone MT19937 state ---
rc = RandCrack()
for w in words:
    rc.submit(w)
print('clone submitted 624 words OK')

# --- simulate lottery on the clone ---
tags = ['sha256'] * 1024 + ['sha3_224'] * 1023 + ['sha1']
for i in range(len(tags) - 1, 0, -1):
    j = rc.predict_randbelow(i + 1)
    tags[i], tags[j] = tags[j], tags[i]
sha1_idx = tags.index('sha1')
print('sha1 position after shuffle:', sha1_idx)

burn = 0
while True:
    tid = rc.predict_randint(1, 11)
    hidx = rc.predict_randint(0, len(tags) - 1)
    if tid > 5 and hidx == sha1_idx:
        amount = rc.predict_randint(1, 10)
        break
    burn += 1
    if burn > 200000:
        raise SystemExit('target ticket not found in simulation range')

print(f'PLAN: burn {burn} pay=0 tickets, then buy 1 paid ticket')
print(f'target ticket_id={tid} hash_idx={hidx} amount={amount}')
