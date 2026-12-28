from horaires import lire, ouvert

assert lire("9h-12h30, 14h-18h") == [(540, 750), (840, 1080)] and lire("14h - 18h et 09:05-12h") == [(545, 720), (840, 1080)]
assert lire("9h-12h;12h-14h") == [(540, 840)] and lire("9h-13h, 10h-11h , 12h-15h") == [(540, 900)]
assert lire("22h-2h") == [(0, 120), (1320, 1440)] and lire("20h-24h") == [(1200, 1440)] and lire("22h-0h") == [(1320, 1440)]
assert lire("") == lire("  ") == lire("Fermé") == lire(" FERMÉ ") == []
for t, m in (("25h-26h", "25h"), ("9h60-10h", "9h60"), ("9h-9h", "9h-9h"), ("matin", "matin"), ("9h-12h,", ""), ("24h-3h", "24h"), ("9h", "9h"), ("9h-12h, midi", "midi")):
    try:
        r = lire(t)
    except ValueError as x:
        assert m in str(x), (t, str(x))
    else:
        raise AssertionError((t, r))
assert ouvert("9h-12h", "9h") and not ouvert("9h-12h", "12h") and ouvert("22h-2h", "1h30") and not ouvert("fermé", "10h")
