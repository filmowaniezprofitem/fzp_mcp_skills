"""Testy biblioteki napisy_lib bez DaVinci Resolve (czyste funkcje + atrapy API)."""
import importlib.util
import json
import os
import re

import pytest

LIB = os.path.join(os.path.dirname(__file__), "..", "skills", "fzp-napisy-z-timeline", "scripts", "napisy_lib.py")


@pytest.fixture()
def L():
    spec = importlib.util.spec_from_file_location("napisy_lib", LIB)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ------------------------------------------------------------------ timecode
@pytest.mark.parametrize("fps", [24, 25, 30, 50, 60, 24000 / 1001])
def test_tc_roundtrip_ndf(L, fps):
    for fr in (0, 1, 59, 1799, 1800, 17982, 107892, 215999):
        assert L.tc2f(L.f2tc(fr, fps, df=False), fps) == fr


@pytest.mark.parametrize("fps", [30000 / 1001, 60000 / 1001])
def test_tc_roundtrip_df(L, fps):
    for fr in range(0, 300000, 37):
        tc = L.f2tc(fr, fps, df=True)
        assert ";" in tc
        assert L.tc2f(tc, fps) == fr, (fr, tc)


def test_df_known_values(L):
    f = 30000 / 1001
    assert L.f2tc(1799, f, df=True) == "00:00:59;29"
    assert L.f2tc(1800, f, df=True) == "00:01:00;02"
    assert L.f2tc(17982, f, df=True) == "00:10:00;00"
    assert L.f2tc(107892, f, df=True) == "01:00:00;00"


def test_global_df_flag(L):
    f = 30000 / 1001
    L.TC_DF = True
    assert L.f2tc(1800, f) == "00:01:00;02"
    L.TC_DF = False
    assert L.f2tc(1800, f) == "00:01:00:00"


def test_f2srt(L):
    assert L.f2srt(25, 25) == "00:00:01,000"
    assert L.f2srt(90000, 25) == "01:00:00,000"
    assert L.f2srt(24, 24000 / 1001) == "00:00:01,001"


# ------------------------------------------------------------------ tekst
def W(t, s, e, sp="S1"):
    return dict(t=t, s=s, e=e, sp=sp)


def test_default_units_sentence_and_speaker(L):
    ws = [W("Dzień", 0, 10), W("dobry.", 10, 20), W("Jak", 25, 30), W("się", 30, 35), W("masz?", 35, 45),
          W("Dobrze.", 50, 60, "S2")]
    u = L.default_units(ws, 25, L.PROFILES["montazowy"])
    assert u == [[0, 1], [2, 3, 4], [5]]


def test_default_units_soft_split_on_relative(L):
    ws = [W("To", 0, 5), W("jest", 5, 10), W("film,", 10, 20), W("który", 20, 25), W("zrobiłem.", 25, 40)]
    u = L.default_units(ws, 25, L.PROFILES["montazowy"])
    assert u == [[0, 1, 2], [3, 4]]


def test_abbreviation_not_sentence_end(L):
    assert not L._sentence_end("np.")
    assert L._sentence_end("koniec.")
    assert L._sentence_end("serio?!")


def test_apply_plan(L):
    ws = [W("nad", 0, 5), W("odra", 5, 10), W("płynie.", 10, 20), W("Potem", 30, 35), W("cisza.", 35, 45),
          W("szum", 50, 55)]
    units = [[0, 1, 2], [3, 4], [5]]
    plan = {"edits": [{"u": 1, "old": "odra", "new": "Odrą"}, {"u": 2, "old": "cisza.", "new": "była cisza."}],
            "split": [{"u": 1, "before": "płynie."}], "drop": [3], "speakers": {"2": "B"}}
    out, err = L.apply_plan(ws, units, plan)
    assert err == []
    assert [[w["t"] for w in u] for u in out] == [["nad", "Odrą"], ["płynie."], ["Potem", "była", "cisza."]]
    assert out[2][0]["sp"] == "B"
    # proporcjonalne czasy przy zmianie liczby slow mieszcza sie w oryginale
    assert out[2][1]["s"] >= 35 and out[2][2]["e"] == 45


def test_apply_plan_join_and_errors(L):
    ws = [W("Raz", 0, 5), W("dwa", 5, 10), W("trzy.", 10, 20)]
    out, err = L.apply_plan(ws, [[0], [1, 2]], {"join": [1]})
    assert err == [] and len(out) == 1 and len(out[0]) == 3
    out, err = L.apply_plan(ws, [[0], [1, 2]], {"edits": [{"u": 1, "old": "nie ma", "new": "x"}]})
    assert err and "nie znaleziono" in err[0]


def test_layout_avoids_hanging_preposition(L):
    ws = "Pojechaliśmy wczoraj z całą rodziną nad samo morze do Gdańska".split()
    lines, cost = L.layout_unit(ws, 42, 2)
    assert len(lines) == 2
    assert all(L._bare(l[-1]) not in L.PREP | L.CONJ | L.ONE_LETTER for l in lines[:-1])
    assert all(len(" ".join(l)) <= 42 for l in lines)


def test_layout_impossible(L):
    assert L.layout_unit(["a" * 50], 42, 2) is None


# ------------------------------------------------------------------ pelny build bez Resolve
def make_workdir(tmp_path, L, fps=25, start_frame=90000, df=False):
    text = ("Dzień dobry, nazywam się Marcin i robię filmy. Dzisiaj pokażę wam, jak zrobić napisy. "
            "To naprawdę nie jest trudne, jeśli wiesz, od czego zacząć. Zaczynamy?").split()
    words, t = [], start_frame + 12
    for i, w in enumerate(text):
        d = 6 + len(w)
        words.append(dict(t=w, s=t, e=t + d, sp="S1" if i < 20 else "S2"))
        t += d + (20 if w.endswith(".") else 2)
    inv = dict(timeline="Test TL", fps=fps, df=df, res=[1920, 1080], orientation="poziom", layout=[42, 2],
               start_tc="01:00:00:00", start_frame=start_frame, end_frame=t + 100, audio=[], lang="pl",
               subtitle_tracks=0)
    w = str(tmp_path)
    L._dump(w, "words.json", words)
    L._dump(w, "timeline.json", dict(cuts=[start_frame + 150, start_frame + 400], inv=inv))
    return w, words


def parse_srt(path):
    blocks = open(path, encoding="utf-8").read().strip().split("\n\n")
    out = []
    for b in blocks:
        lines = b.split("\n")
        m = re.match(r"(\d\d):(\d\d):(\d\d),(\d{3}) --> (\d\d):(\d\d):(\d\d),(\d{3})$", lines[1])
        assert m, lines[1]
        v = [int(x) for x in m.groups()]
        st = ((v[0] * 60 + v[1]) * 60 + v[2]) * 1000 + v[3]
        en = ((v[4] * 60 + v[5]) * 60 + v[6]) * 1000 + v[7]
        out.append((int(lines[0]), st, en, lines[2:]))
    return out


@pytest.mark.parametrize("profile", ["montazowy", "netflix"])
def test_build_end_to_end(tmp_path, L, profile):
    w, words = make_workdir(tmp_path, L)
    print(L.prepare(w, profile))
    r = L.build(w, {}, profile)
    assert "errors" not in r
    assert r["params"]["words"] == len(words)
    assert not [x for x in r["warnings"] if "liczba slow" in x]
    subs = parse_srt(r["files"][0])
    assert [s[0] for s in subs] == list(range(1, len(subs) + 1))
    for (_, st, en, lines), nxt in zip(subs, subs[1:] + [None]):
        assert en > st
        assert len(lines) <= 2 and all(len(l) <= 42 for l in lines)
        if nxt:
            assert nxt[1] >= en
    # plik do Resolve: bezwzgledny TC (01:00:00), dla klienta: od zera
    assert subs[0][1] >= 3600 * 1000
    assert r["delivery"] and parse_srt(r["delivery"][0])[0][1] < 3600 * 1000
    assert os.path.exists(os.path.join(w, "plan.json")) and os.path.exists(os.path.join(w, "params.json"))


def test_rebuild_keeps_plan_and_overrides(tmp_path, L):
    w, words = make_workdir(tmp_path, L)
    L.prepare(w)
    r1 = L.build(w, {"edits": [{"u": 1, "old": "Marcin", "new": "Marcin Testowy", "ok": True}]}, "montazowy")
    r2 = L.rebuild(w, profile="netflix", max_chars=32)
    assert r2["params"]["profile"] == "netflix" and r2["params"]["max_chars"] == 32
    assert r2["params"]["words"] == r1["params"]["words"] == len(words) + 1
    assert any("Testowy" in p for p in r2["preview"])
    for _, _, _, lines in parse_srt(r2["files"][0]):
        assert all(len(l) <= 32 for l in lines)
    assert r2["files"][0] != r1["files"][0]  # nowa wersja _v2, stara zostaje


def test_rebuild_plan_patch(tmp_path, L):
    w, _ = make_workdir(tmp_path, L)
    L.prepare(w)
    L.build(w, {"drop": [1]}, "montazowy")
    r = L.rebuild(w, plan_patch={"drop": [2]})
    assert json.load(open(os.path.join(w, "plan.json"), encoding="utf-8"))["drop"] == [1, 2]
    assert "errors" not in r


def test_build_df_preview(tmp_path, L):
    w, _ = make_workdir(tmp_path, L, fps=30000 / 1001, start_frame=107892, df=True)
    L.prepare(w)
    r = L.build(w, {}, "montazowy")
    assert all(";" in p.split(" ")[1] for p in r["preview"])


def test_build_per_speaker(tmp_path, L):
    w, _ = make_workdir(tmp_path, L)
    L.prepare(w)
    r = L.build(w, {}, "montazowy", per_speaker=True)
    assert len(r["files"]) == 2 and set(r["counts"]) == {"S1", "S2"}


def test_soft_speed_warnings_separated(tmp_path, L):
    w, words = make_workdir(tmp_path, L)
    for x in words:  # szybka mowa: skracamy czasy slow
        x["e"] = x["s"] + max(1, (x["e"] - x["s"]) // 2)
    L._dump(w, "words.json", words)
    L.prepare(w)
    r = L.build(w, {}, "netflix")
    cps = lambda x: float(re.search(r"([\d.]+) zn/s", x).group(1))
    assert all(15 < cps(x) <= 17 for x in r["warnings_soft"])
    assert all(cps(x) > 17 for x in r["warnings"] if "szybki napis" in x)


# ------------------------------------------------------------------ 3.2: podzial, uklad, korekty
TEXT = ("Pamiętam, jak pierwszy raz stanąłem na planie, z którym nie miałem wcześniej nic wspólnego. "
        "Chcielibyśmy podziękować wszystkim, którzy nas wspierali, bo bez nich nie bylibyśmy tu, gdzie jesteśmy. "
        "Myślę, że to był dobry rok. Nie wiem, co będzie dalej, ale na pewno się nie poddamy.")


def text_workdir(tmp_path, L, text=TEXT, layout=(42, 2), orientation="poziom", pause=15):
    words, t = [], 10
    for x in text.split():
        d = max(3, int((len(x) + 0.6) / 15 * 25))
        words.append(dict(t=x, s=t, e=t + d, sp="S1"))
        t += d + (pause if x[-1] in ".?!" else 4 if x[-1] == "," else 0)
    w = str(tmp_path)
    inv = dict(timeline="T", fps=25, df=False, res=[1920, 1080], orientation=orientation, layout=list(layout),
               start_tc="00:00:00:00", start_frame=0, end_frame=t + 50, audio=[], lang="pl", subtitle_tracks=0)
    L._dump(w, "words.json", words)
    L._dump(w, "timeline.json", dict(cuts=[], inv=inv))
    L.prepare(w)
    return w


def lines_of(r):
    return [p.split(" ", 2)[2] for p in r["preview"]]


def test_full_density_joins_clauses(tmp_path, L):
    r = L.build(text_workdir(tmp_path, L), {})
    ls = lines_of(r)
    assert "Myślę, że to był dobry rok." in ls
    assert "Chcielibyśmy podziękować wszystkim, / którzy nas wspierali," in ls
    assert not any(l in ("Myślę,", "Pamiętam,", "Nie wiem,") for l in ls)


def test_sentences_never_share_subtitle(tmp_path, L):
    for l in lines_of(L.build(text_workdir(tmp_path, L), {})):
        assert not any(L._sentence_end(t) for t in l.split()[:-1])


def test_short_density_cuts_more_and_uses_one_line(tmp_path, L):
    w = text_workdir(tmp_path, L, layout=(24, 3), orientation="pion")
    a = L.build(w, {})
    b = L.rebuild(w, density="krotkie")
    assert b["counts"]["all"] > a["counts"]["all"]
    assert b["params"]["max_chars"] == 24 and b["params"]["max_lines"] == 1
    assert not any(" / " in l for l in lines_of(b))
    c = L.rebuild(w, density="pelne")
    assert lines_of(c) == lines_of(a) and c["params"]["max_lines"] == 3
    assert "errors" in L.rebuild(w, density="inne")


def test_split_and_join_are_respected(tmp_path, L):
    w = text_workdir(tmp_path, L, "Myślę, że to był dobry rok. Tak. Na pewno.")
    ls = lines_of(L.build(w, {"split": [{"u": 2, "before": "dobry"}]}))
    assert "dobry rok." in ls
    n = [i for i, u in enumerate(L._load(w, "units.json"), 1)][-2]
    assert "Tak. Na pewno." in " ".join(lines_of(L.build(w, {"join": [n]}))).replace(" / ", " ")


def test_no_hanging_words_at_line_and_subtitle_ends(tmp_path, L):
    r = L.build(text_workdir(tmp_path, L), {})
    assert not [x for x in r["warnings"] if "wiszace" in x]


def test_words_preserved_in_all_modes(tmp_path, L):
    w = text_workdir(tmp_path, L)
    for kw in ({}, dict(density="krotkie"), dict(max_chars=18, max_lines=1), dict(max_chars=32, max_lines=2)):
        r = L.build(w, {}, **kw)
        assert " ".join(lines_of(r)).replace(" / ", " ") == TEXT
        M, N = r["params"]["max_chars"], r["params"]["max_lines"]
        for l in lines_of(r):
            assert len(l.split(" / ")) <= N and all(len(x) <= M for x in l.split(" / "))


def test_relayout(tmp_path, L):
    w = text_workdir(tmp_path, L)
    r = L.build(w, {})
    n = next(i for i, l in enumerate(lines_of(r), 1) if l.startswith("Myślę"))
    r2 = L.relayout(w, [{"n": n, "text": "Myślę, / że to był | dobry rok."}])
    ls = lines_of(r2)
    assert "layout_errors" not in r2 and "Myślę, / że to był" in ls and "dobry rok." in ls
    # przetrwa korekte innego miejsca i zmiane profilu
    r3 = L.rebuild(w, profile="netflix", plan_patch={"edits": [{"u": 1, "old": "Pamiętam,", "new": "pamiętam,"}]})
    assert "Myślę, / że to był" in lines_of(r3)
    # inny uklad: reczne zlamanie nie obowiazuje i jest to zgloszone
    r4 = L.rebuild(w, max_chars=32)
    assert r4["layout_skipped"] == 1 and "Myślę, / że to był" not in lines_of(r4)


def test_relayout_rejects_changed_words_and_too_long(tmp_path, L):
    w = text_workdir(tmp_path, L)
    r = L.build(w, {})
    bad = L.relayout(w, [{"n": 1, "text": "coś innego"}, {"n": 999, "text": "x"}, {"n": [1, 3], "text": "x"},
                         {"n": 1, "text": lines_of(r)[0] + " /"}])
    assert len(bad["layout_errors"]) == 4 and lines_of(bad) == lines_of(r)


@pytest.mark.parametrize("old,new,kind", [
    ("odra", "Odra", "forma"), ("tak tak", "tak, tak.", "forma"),
    ("napewno", "na pewno", "drobna"), ("zrobilem", "zrobiłem", "drobna"), ("dzis", "Dziś", "drobna"),
    ("filmy", "filmu", "drobna"),
    ("dwadzieścia", "20", "istotna"), ("250", "205", "istotna"), ("wiem", "nie wiem", "istotna"),
    ("niezły", "zły", "istotna"), ("kowalsky", "Kowalski", "istotna"), ("kot", "dom", "istotna"),
    ("no i", "", "istotna"), ("bardzo", "bardzo dobrze", "istotna")])
def test_edit_kind(L, old, new, kind):
    assert L.edit_kind(old, new) == kind


def test_pending_accept_reject(tmp_path, L):
    w = text_workdir(tmp_path, L, "Mamy dwie maszyny i jeden garaż. Wszystko poszlo dobrze.")
    plan = {"edits": [{"u": 1, "old": "dwie", "new": "trzy"}, {"u": 1, "old": "garaż.", "new": "warsztat."},
                      {"u": 2, "old": "poszlo", "new": "poszło"}]}
    r = L.build(w, plan)
    txt = " ".join(lines_of(r))
    assert "dwie" in txt and "garaż" in txt and "poszło" in txt
    assert len(r["pending"]) == 2 and [m["new"] for m in r["minor"]] == ["poszło"]
    pid = next(p["id"] for p in r["pending"] if p["new"] == "trzy")
    r = L.rebuild(w, accept=[pid])
    txt = " ".join(lines_of(r))
    assert "trzy" in txt and "garaż" in txt and "warsztat" not in txt and r["pending"] == []


def test_pending_limit(tmp_path, L):
    w = text_workdir(tmp_path, L, " ".join("słowo%s jest." % c for c in "abcdefghijklmnopqrst"))
    r = L.build(w, {"edits": [{"u": i, "old": "jest.", "new": "zostało."} for i in range(1, 21)]})
    assert len(r["pending"]) == 15 and len(r["uncertain"]) == 5
    assert " ".join(lines_of(L.rebuild(w, accept="all"))).count("zostało.") == 15


def test_ambiguous_edit_is_error_not_first_match(tmp_path, L):
    w = text_workdir(tmp_path, L, "to nie jest to o czym mówiłem.")
    r = L.build(w, {"edits": [{"u": 1, "old": "to", "new": "To"}]})
    assert "2 razy" in r["errors"][0]
    r = L.build(w, {"edits": [{"u": 1, "old": "to", "new": "To", "nth": 1}]})
    assert lines_of(r)[0].startswith("To nie jest to")


def test_unknown_unit_is_error(tmp_path, L):
    assert "errors" in L.build(text_workdir(tmp_path, L), {"edits": [{"u": 99, "old": "a", "new": "b"}]})


def test_long_text_without_punctuation_is_fast(tmp_path, L):
    import time
    w = text_workdir(tmp_path, L, " ".join(["a ja wtedy jeszcze nie wiedziałem że to będzie trwało tyle lat"] * 500))
    t = time.time()
    r = L.build(w, {})
    assert "errors" not in r and time.time() - t < 10


class LangProject:
    def __init__(self, needs_ext=True, supports=True):
        self.v, self.needs, self.sup = {"transcriptionLanguage": "auto", "transcriptionExtendedLanguageSupport": "0"}, needs_ext, supports

    def GetSetting(self, k):
        return self.v.get(k)

    def SetSetting(self, k, x):
        if k == "transcriptionLanguage" and (not self.sup or self.needs and self.v["transcriptionExtendedLanguageSupport"] != "1"):
            return False
        self.v[k] = x
        return True


def test_polish_needs_extended_languages(L):
    p = LangProject()
    assert L.set_transcription_language(p, "pl") and p.v["transcriptionLanguage"] == "pl"
    assert not L.set_transcription_language(LangProject(supports=False), "pl")


# ------------------------------------------------------------------ atrapy API Resolve
class FakeResolve:
    def __init__(self, v, prod="DaVinci Resolve Studio"):
        self.v, self.prod = v, prod

    def GetVersionString(self):
        return self.v

    def GetProductName(self):
        return self.prod


def test_check_env(L):
    assert L.check_env(FakeResolve("21.1.0.12"))["ok"]
    assert L.check_env(FakeResolve("22.0"))["ok"]
    assert not L.check_env(FakeResolve("20.3.1"))["ok"]
    r = L.check_env(FakeResolve("21.1", "DaVinci Resolve"))
    assert not r["ok"] and "Studio" in r["reason"]


class FakeProject:
    def __init__(self, presets):
        self.presets = presets

    def GetRenderPresetList(self):
        return self.presets


def test_snapshot_refuses_abandoned(tmp_path, L):
    with pytest.raises(RuntimeError, match="PORZUCONY_PRZEBIEG"):
        L.snapshot(None, FakeProject([L.BACKUP_PRESET]), str(tmp_path))


def test_find_abandoned(tmp_path, L, monkeypatch):
    monkeypatch.setattr(L, "desktop_dir", lambda: str(tmp_path / "nie_ma"))
    base = tmp_path / "Napisy_X"
    for name, fin in (("a", True), ("b", False)):
        (base / name).mkdir(parents=True)
        (base / name / "state.json").write_text(json.dumps(dict(finished=fin)), encoding="utf-8")
    r = L.find_abandoned(FakeProject([L.BACKUP_PRESET]), str(base))
    assert r["preset"] is True
    assert r["workdirs"] == [str(base / "b")]


def test_new_workdir_unique(tmp_path, L):
    a = L.new_workdir(str(tmp_path), "Mój timeline: v2")
    b = L.new_workdir(str(tmp_path), "Mój timeline: v2")
    assert a != b and os.path.isdir(a) and os.path.isdir(b)
    assert ":" not in os.path.basename(a)
