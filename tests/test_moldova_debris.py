"""Dec 26 2026: drone debris in Moldova stops at L3; L4 needs harm in Moldova on two outlets."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import moldova_signal_interpreter as M  # noqa: E402
from europe_evidence import build_corpus  # noqa: E402


def art(title, source, desc=''):
    return {'title': title, 'source': source, 'description': desc, 'source_type': 'gnews', 'language': 'eng'}


def level(articles):
    corpus = build_corpus({'articles_en': articles}, article_keys=('articles_en',), strict=True)
    lines = M._score_red_lines(corpus)
    air = M._rl(lines, 'airspace_violation')
    air['harm_outlets'] = M._airspace_harm_outlets(corpus)
    return air['status'], air['harm_outlets'], M._russia_pressure(lines)['level']


def check(name, got, want):
    ok = got == want
    print('%s %s: got %r want %r' % ('PASS' if ok else 'FAIL', name, got, want))
    return ok


def main():
    ok = True
    debris = [art('Suspected drone wreckage found in Moldova near Ukrainian border', 'TVP World'),
              art('Drone debris found in Moldova', 'Yahoo'),
              art('Drone debris found in Moldova, no one was injured', 'Reuters'),
              art('Drone wreckage found in Moldova after Odesa strikes', 'AP News'),
              art('Drone debris in Moldova: police cordon off field', 'Moldpres'),
              art('Drone wreckage in Moldova near Soroca', 'NewsMaker'),
              art('Drone debris found in Moldova village', 'Euronews')]
    ok &= check('Dec 26: seven outlets, debris only -> L3', level(debris), ('BREACHED', 0, 3))
    harm = debris + [art('Drone crashed in Moldova, two people injured', 'Reuters'),
                     art('Drone crashed in Moldova and damaged a house', 'BBC')]
    ok &= check('harm on two outlets -> L4', level(harm)[1:], (2, 4))
    one = debris + [art('Drone crashed in Moldova, two people injured', 'Reuters')]
    ok &= check('harm on one outlet -> still L3', level(one)[1:], (1, 3))
    calm = debris + [art('Drone fell in Moldova; nobody was hurt', 'Reuters'),
                     art('Drone crashed in Moldova without casualties', 'BBC')]
    ok &= check('"nobody was hurt" is not harm -> L3', level(calm)[1:], (0, 3))
    ok &= check('other lines keep L4 (energy cutoff breached)',
                level(debris + [art('Moldova blackout after gas cutoff', 'Reuters'),
                                art('Moldova rolling blackouts begin', 'BBC')])[2], 4)
    # Harm placed in Ukraine, not Moldova (coordinator's cases, Dec 26): stays L3.
    odesa = debris + [art('Drone debris found in Moldova after Odesa strikes kill three', 'Reuters'),
                      art('Drone wreckage found in Moldova, Ukraine says 4 injured in Odesa', 'BBC'),
                      art('Resturi de dronă găsite în Republica Moldova, după atacurile asupra Odesei: trei morți',
                          'Digi24'),
                      art('В Молдове нашли обломки дрона, в Одессе погибли три человека', 'NewsMaker')]
    ok &= check('harm in Odesa (EN, RO, RU) -> still L3', level(odesa)[1:], (0, 3))
    # Harm placed in Moldova, one per language.
    ok &= check('EN harm in Moldova', M._harm_in_moldova('Drone crashed in Moldova, two people injured'), True)
    ok &= check('EN harm in a Moldovan town',
                M._harm_in_moldova('Drone wreckage found in Moldova; house damaged in Soroca'), True)
    ok &= check('RO harm in Moldova',
                M._harm_in_moldova('Dronă căzută în Republica Moldova: doi oameni răniți'), True)
    ok &= check('RU harm in Moldova',
                M._harm_in_moldova('В Молдове нашли обломки дрона, пострадали два человека'), True)
    ok &= check('RO harm in Odesa', M._harm_in_moldova(
        'Resturi de dronă găsite în Republica Moldova, după atacurile asupra Odesei: trei morți'), False)
    ok &= check('RU harm in Odesa', M._harm_in_moldova(
        'В Молдове нашли обломки дрона, в Одессе погибли три человека'), False)
    ok &= check('Moldova and Ukraine in one clause is not counted',
                M._harm_in_moldova('Moldova says Russian drone attack on Ukraine killed three'), False)
    ok &= check('"Russian drone" alone does not move the harm away',
                M._harm_in_moldova('Russian drone crashed in Moldova and damaged a house'), True)
    # Today's seven headlines (live, Dec 26 6:30 PM UTC): debris only -> L3.
    today = [art('Suspected drone wreckage found in Moldova near Ukrainian border', 'TVP World'),
             art('Drone debris found in Moldova', 'Yahoo'),
             art('В Молдове нашли обломки беспилотника', 'Українська правда')]
    ok &= check("today's evidence headlines: no harm",
                [M._harm_in_moldova(a['title']) for a in today], [False, False, False])
    print('ALL PASS' if ok else 'SOME FAILED')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
