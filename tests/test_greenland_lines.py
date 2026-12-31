"""Dec 31 2026: the Greenland statement lines, on headlines of 2025 and 2026.

Each row is (line, the headline as printed, 1 = belongs on the line, 0 = does not).
The rules were written on other headlines first and then met these; the misses were fixed after.
"""
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import greenland_lines as G  # noqa: E402
import greenland_signal_interpreter as I  # noqa: E402

HEADLINES = [
    ('pushback', 'JD Vance slams Denmark during visit to U.S. space base in Greenland', 0),
    ('us_moves', 'JD Vance slams Denmark during visit to U.S. space base in Greenland', 1),
    ('us_moves', 'US VP Vance lands in Greenland as anger mounts over Trump takeover bid', 1),
    ('us_moves', 'U.S. Delegation Visits Greenland Amid Trump Pressure Campaign', 1),
    ('pushback', "Denmark rebukes US for 'tone' after Vance's Greenland visit", 1),
    ('independence', "Vance's new Greenland pitch: Independence then partnership", 1),
    ('pushback', 'Greenlanders tell Americans ‘go home’ at rowdy opening of US Consulate', 1),
    ('pushback', 'Greenlanders Turn Their Backs on New US Consulate', 1),
    ('pushback', 'Greenlanders demonstrate against Trump as US diplomats open new consulate', 1),
    ('pushback', "'Go home USA': Greenlanders protest new American consulate as PM snubs opening", 1),
    ('us_moves', 'US Opens Greenland Consulate as Unease Grows Over Trump Push', 1),
    ('us_moves', 'U.S. and Denmark reach deal to build U.S. military presence in Greenland', 1),
    ('us_claim', "Trump says Denmark to give US 'permanent control' over Greenland security", 1),
    ('us_claim', "Denmark's leaders are cautiously optimistic about Trump's announcement of a Greenland deal", 0),
    ('us_force', "Denmark's leaders are cautiously optimistic about Trump's announcement of a Greenland deal", 0),
    ('pushback', 'Danish prime minister says a US takeover of Greenland would mark the end of NATO', 1),
    ('pushback', 'Denmark threatens to end postwar peace under NATO if Trump seizes Greenland', 1),
    ('us_claim', 'Trump renews push to annex Greenland after Venezuela strike', 1),
    ('us_force', 'Danish prime minister says a US takeover of Greenland would mark the end of NATO', 0),
    ('us_claim', 'Greenland wants prosperity payoff from US and Danish military buildup', 0),
    ('us_claim', 'Greenland Opens New Airport to Grow Tourism Amid Trump Pressure', 0),
    ('us_moves', 'Greenland Opens New Airport to Grow Tourism Amid Trump Pressure', 0),
    ('independence', 'Greenland opens new international airport to lure tourists as it eyes future independence', 1),
    ('us_claim', 'Greenland’s tourism nears limit, mining difficult as budget turns red', 0),
    ('defense', 'Denmark to invest $253M in port and other infrastructure in Greenland as US interest intensifies', 1),
    ('us_claim', 'What Trump Doesn’t Understand About Greenland', 0),
    ('pushback', 'Grönland eröffnet dritten Zivilflughafen', 0),
    ('us_claim', 'Trump signs ‘tremendous’ Arctic security deal with Denmark, Greenland', 0),
    ('pushback', 'Trump signs ‘tremendous’ Arctic security deal with Denmark, Greenland', 0),
    ('us_trade', 'Trump says 8 EU countries to be charged 10% tariff for opposing US control of Greenland', 1),
    ('us_trade', 'Trump says he will impose 10% tariffs on countries that send military forces to Greenland', 1),
    ('us_trade', 'Europeans reeling as Trump threatens tariffs on 8 countries over Greenland dispute', 1),
    ('us_trade', "Europe warns of 'dangerous downward spiral' after Trump threatens tariffs over Greenland", 1),
    ('us_trade', 'Trump says he will impose tariffs on countries that oppose Greenland plan', 1),
    ('us_trade', 'Europe Promises United Response to Trump’s Greenland Tariffs', 1),
    ('us_offer', 'Trump says he will impose tariffs on countries that oppose Greenland plan', 0),
    ('us_force', 'Trump says he will impose 10% tariffs on countries that send military forces to Greenland', 0),
    ('russia', "Russia notes Trump's dispute with NATO allies over Greenland as European troops head to Arctic for war games", 1),
    ('russia', 'Russia calls NATO "unpredictable" amid divide over Greenland', 1),
    ('russia', 'Russia ready to respond to any US weapons deployment in Greenland: Ryabkov', 1),
    ('us_moves', 'Russia ready to respond to any US weapons deployment in Greenland: Ryabkov', 0),
    ('russia', 'Russia warns of military response if US deploys weapons on Greenland', 1),
    ('us_force', 'Russia warns of military response if US deploys weapons on Greenland', 0),
    ('us_claim', "Moscow closely monitoring Trump's Greenland ambitions, Kremlin claims", 0),
    ('russia', "Russia's top diplomat says NATO faces a deep crisis over Greenland", 1),
    ('russia', 'Russia says NATO talk of Moscow and Beijing being a threat to Greenland is a myth to create hysteria', 1),
    ('us_force', 'Russia says NATO talk of Moscow and Beijing being a threat to Greenland is a myth to create hysteria', 0),
    ('pushback', 'Denmark PM urges Trump to stop threats to take over Greenland', 1),
    ('us_force', 'Denmark PM urges Trump to stop threats to take over Greenland', 0),
    ('pushback', 'Denmark prime minister urges Trump to stop Greenland take over threats', 1),
    ('pushback', 'Greenland minister: Trump push to acquire bases as sovereign US territory a ‘red line’', 1),
    ('pushback', 'Denmark and Greenland reject Trump’s push for US control of Greenland', 1),
    ('us_claim', 'Denmark and Greenland reject Trump’s push for US control of Greenland', 0),
    ('pushback', 'Denmark prime minister calls on Trump to "stop the threats" about Greenland', 1),
    ('pushback', 'PMs of Greenland, Denmark tell Trump to stop U.S. takeover threats', 1),
    ('pushback', "'Wrong and disrespectful': Greenland denounces renewed US threats to annex island", 1),
    ('pushback', "Denmark's PM urges Trump to 'stop the threats' of annexing Greenland", 1),
    ('pushback', "'We are not some piece of ice': Greenland hits back at Trump's Arctic insult", 1),
    ('pushback', 'Greenland says ‘no more fantasies about annexation’ after Trump remarks', 1),
    ('pushback', "Denmark, Greenland leaders stand united against Trump's Greenland takeover call ahead of key meeting", 1),
    ('us_force', "Denmark, Greenland leaders stand united against Trump's Greenland takeover call ahead of key meeting", 0),
    ('us_force', 'Rubio downplays threat of military invasion of Greenland and instead pushes plans to buy the island', 0),
    ('us_force', 'Trump discussing Greenland purchase, not ruling out military action', 1),
    ('us_offer', 'Rubio says he plans to meet Danish officials next week to talk about US interest in Greenland', 0),
    ('us_force', "Using military in Greenland 'always an option,' White House says", 1),
    ('us_force', 'Trump administration suggests force an option to take over Greenland', 1),
    ('us_force', 'White House discussing ‘options’ to acquire Greenland, says military use isn’t off the table', 1),
    ('us_moves', 'Where is the US opening new military bases in Greenland?', 0),
    ('us_moves', 'Trump’s Greenland deal expands permanent US military presence in Arctic', 1),
    ('us_moves', 'US to open two new military bases in Greenland, sources say', 1),
    ('us_moves', 'Desolate Arctic outpost likely to host US troops under new Greenland deal', 1),
    ('us_moves', 'U.S. plans Greenland air bases in 2027 to support fighter deployments and Arctic missile warning', 1),
    ('us_moves', 'US to build two military bases in southern and eastern Greenland', 1),
    ('us_force', 'US to build two military bases in southern and eastern Greenland', 0),
    ('us_claim', "Trump's New Greenland Bases Are Planned for a Village of 139 People and an Arctic Dog-Sled Patrol Outpost", 0),
    ('defense', 'Denmark sends more troops to Greenland amid tensions with Trump', 1),
    ('defense', 'Denmark ramps up defenses in Greenland as Trump zeros in on control of territory', 1),
    ('us_moves', 'Denmark sends more troops to Greenland amid tensions with Trump', 0),
    ('defense', 'Europeans send military personnel to Greenland in message to Trump', 1),
    ('defense', 'Denmark deploys troops as Trump pressures allies over Greenland', 1),
    ('defense', 'Denmark boosting military presence in Greenland from today', 1),
    ('pushback', 'Mette Frederiksen til USA: Stop truslerne mod Grønland', 1),
    ('us_force', 'Trump’s Greenland obsession had Denmark fully prepping for war against America: report', 0),
    ('defense', 'Danmark sender militære forstærkninger til Grønland', 1),
    ('us_force', 'Trump Won’t Rule Out Military Force to Acquire Greenland', 1),
    ('us_force', "Using military in Greenland 'always an option,' White House says", 1),
    ('us_force', 'Trump administration suggests force an option to take over Greenland', 1),
    ('us_force', 'Trump doubles down on plans to annex Greenland citing ‘Russian threat’ to island', 1),
    ('us_force', 'Trump threatens to take Greenland ‘the hard way’, citing Arctic strategy', 1),
    ('us_force', 'White House refuses to rule out military action to take control of Greenland', 1),
    ('us_force', 'Trump now says he won’t use force to acquire Greenland', 0),
    ('us_force', 'Trump Says He Won’t Use Force Over Greenland, Seeks Negotiations', 0),
    ('us_force', 'Trump rules out using military force to acquire Greenland', 0),
    ('us_force', 'Trump rules out force, tariffs, says Greenland deal framework reached', 0),
    ('us_force', 'Greenland’s leader says he feared US military capture amid Trump interest', 0),
    ('us_force', 'Greenland made contingency plan for possible kidnap of PM during US tensions', 0),
    ('us_force', 'Will US invade Greenland? Prediction market gauges chances', 0),
    ('us_force', "How far will Trump go to take Greenland? He says 'you'll find out.'", 0),
    ('us_force', 'Greenland? Colombia? 6 countries where the "Don-roe Doctrine" may take Trump next', 0),
    ('us_force', 'Danske politikere: Angreb på Cuba ændrer ikke risikoen for Grønland', 0),
    ('us_trade', 'Trump threatens tariffs over Greenland, calls it vital for security', 1),
    ('us_trade', 'Trump threatens tariffs on countries that don’t back Greenland takeover plan', 1),
    ('us_trade', 'Trump says 8 European countries will be charged 10% tariff for opposing US control of Greenland', 1),
    ('us_trade', 'Trump Hits 8 NATO Allies With Tariffs as He Pursues Greenland', 1),
    ('us_trade', 'Europeans reeling as Trump threatens tariffs on 8 countries over Greenland dispute', 1),
    ('us_trade', 'Trump announces tariffs on 8 NATO allies in latest push to acquire Greenland', 1),
    ('us_trade', 'Trump to hit eight European countries with 10% import tax over Greenland dispute', 1),
    ('us_trade', "Trump backs off tariff threats and hails 'framework of a future deal' on Greenland", 0),
    ('us_trade', "Trump cancels tariff threat over Greenland, says NATO agreed to 'framework' of future Arctic deal", 0),
    ('us_trade', 'Trump drops tariff threat, says he won’t take Greenland by force', 0),
    ('us_trade', 'Trump backs down on Greenland tariffs, says deal framework reached', 0),
    ('us_offer', 'Trump will offer ‘$100k to every Greenlander’', 1),
    ('us_offer', 'Trump administration mulls payments to sway Greenlanders to join US', 1),
    ('us_offer', 'Trump plots six-figure offers to Greenlanders to convince them to join the US, report says', 1),
    ('us_offer', 'Trump admin reportedly considers paying each Greenland resident up to $100K amid US takeover talks', 1),
    ('us_offer', 'Trump plots offer to buy Greenland as NATO ally Denmark seethes', 1),
    ('us_moves', 'U.S. Inspects Greenland Airfield Once Considered for Military Base', 1),
    ('us_moves', 'USA plans to establish new bases on Greenland', 1),
    ('us_moves', 'US needs to put its footprint back on Greenland, Trump envoy says', 1),
    ('us_moves', "Louisiana governor picked as Trump's envoy headed to Washington to discuss Greenland", 1),
    ('defense', "European troops arrive in Greenland to boost the Arctic island's security", 1),
    ('defense', 'European troops arrive in Greenland as US-Denmark talks fail', 1),
    ('defense', 'Troops from Europe deploy to Greenland in rapid 2-day mission as Trump eyes US takeover', 1),
    ('defense', 'Denmark sends more troops to Greenland amid tensions with Trump', 1),
    ('defense', 'Denmark ramps up defenses in Greenland as Trump zeros in on control of territory', 1),
    ('defense', 'Two Danish EH101 Helicopters and a Frigate Have Arrived in Greenland', 1),
    ('defense', 'Forsvaret opretter ny enhed med Grønlandske Rangers', 1),
    ('defense', 'The Danish Armed Forces increases presence and training activity in and around Greenland', 1),
    ('russia', 'Russia’s top diplomat says NATO faces a deep crisis over Greenland', 1),
    ('russia', 'Russia ready to respond to any US weapons deployment in Greenland: Ryabkov', 1),
    ('russia', 'Kremlin says Russia considers Greenland part of Denmark', 1),
    ('russia', 'Greenland dispute stems from colonial era legacy — Lavrov', 1),
    ('russia', "Medvedev advises Trump to 'take' Greenland before it choses to join Russia", 1),
    ('us_claim', 'Russia Pushes Fiction of Full U.S. Control Over Greenland', 0),
    ('china', 'China Says US Shouldn’t Use Other Countries as ‘Pretext’ to Pursue Its Interests in Greenland', 1),
    ('china', 'China opposes using it as pretext for selfish gains on Greenland: spokesperson', 1),
    ('pushback', "Greenland's prime minister says the US will not get the island", 1),
    ('pushback', "Greenland's prime minister says island can't be bought and US isn't showing respect", 1),
    ('pushback', 'Greenland’s New Prime Minister Says Trump Won’t Get Island', 1),
    ('pushback', '‘The US won’t get that’: Greenland rejects Trump’s claim over the territory', 1),
    ('pushback', 'Grønlands regeringsleder: Vi vil ikke ejes af USA. Vi vælger Danmark', 1),
    ('pushback', 'Denmark PM urges Trump to stop ‘threatening’ Greenland', 1),
    ('pushback', "Danish PM says Greenland is 'not for sale' as Trump joins NATO leaders in Turkey", 1),
    ('pushback', "European leaders push back on Trump's comments about a U.S. takeover of Greenland", 1),
    ('pushback', "Greenland's party leaders firmly reject Trump's push for U.S. takeover of island", 1),
    ('pushback', 'Denmark Hits Back at Trump Over ‘We Got Greenland’ Claim', 1),
    ('pushback', "Denmark rebuffs Trump's 'we got Greenland' remark", 1),
    ('pushback', "Greenland slaps down Trump's claim US controls Arctic Island", 1),
    ('pushback', 'Greenland’s leader rebukes Trump over claim that US owns island ‘forever’', 1),
    ('pushback', 'Grønlands regeringsleder efter Trump-udtalelse: USA vil aldrig eje os', 1),
    ('pushback', 'Grønlands regeringsleder går til modangreb på Trump', 1),
    ('pushback', 'Jens-Frederik Nielsen Trumpimut: Kalaallit Nunaat USA-p pigilinngisaannassavaa', 1),
    ('pushback', 'Danish FM says US conquer of Greenland not acceptable', 1),
    ('pushback', 'Mette F.: Alting hører op hvis USA angriber Grønland', 1),
    ('us_claim', 'Trump på G20-topmøde: Vi har Grønland for evigt', 1),
    ('us_claim', "BREAKING Trump med gigantisk melding: 'Grønland er vores for evigt'", 1),
    ('us_claim', "'Greenland is ours, forever': Trump makes stunning claim, thanks Denmark & Nato", 1),
    ('us_claim', 'Trump Says “We Have Greenland Now. Forever” — Greenland’s Prime Minister: “Not Now and Not Forever”', 1),
    ('us_claim', "Trump again says 'we need Greenland' after Danish officials outline 'fundamental disagreement'", 1),
    ('us_claim', 'Donald Trump claims to have full control of Greenland by agreement', 1),
    ('us_claim', 'Trump still aims for control of Greenland, its PM Nielsen warns', 1),
    ('us_claim', "Trump calls anything less than Greenland ownership 'unacceptable'", 1),
    ('us_claim', 'Trump Renews Push for U.S. Control of Greenland at NATO Summit; Danish Prime Minister Mette Frederiksen Vows It Is ‘Not for Sale’', 1),
    ('independence', 'Greenland government party plans independence vote after upcoming election', 1),
    ('independence', 'Greenland vote in Danish election to test sentiment on independence and Denmark ties', 1),
    ('minerals', 'Greenland Approves Tanbreez Rare-Earth Mine While Kvanefjeld Stays Blocked', 1),
    ('minerals', 'Greenland’s critical minerals require patient statecraft', 1),
    ('cuba_link', 'Mette Frederiksen får alvorlig advarsel efter USA\'s angreb på Cuba: "Danmark bør være bekymret"', 1),
    ('cuba_link', 'Government faces calls from support parties to condemn U.S. attack on Cuba in Denmark', 1),
    ('us_claim', 'Greenland parliament backs temporary ban on deep-sea football', 0),
    ('pushback', 'Greenland parliament backs temporary ban on deep-sea football', 0),
    ('us_force', 'Greenland parliament backs temporary ban on deep-sea football', 0),
    ('us_claim', 'Greenland gains access to new financing opportunities under deal with EU investment bank', 0),
    ('pushback', 'Greenland gains access to new financing opportunities under deal with EU investment bank', 0),
    ('us_claim', 'Denmark approves security deal with U.S. and Greenland', 0),
    ('us_force', 'Denmark approves security deal with U.S. and Greenland', 0),
    ('us_claim', "Danes boycott US goods: 'We need control over our own shopping', says Greenland shopper", 0),
    # Second review, Dec 31: made-up headlines, then more real ones.
    ('us_claim', "Trump says US 'controls' Greenland after Cuba strike", 1),
    ('us_claim', "Trump's envoy Landry says Greenland should be American", 1),
    ('us_moves', "Trump's envoy Landry says Greenland should be American", 0),
    ('us_moves', 'Vance to visit Pituffik base in January', 1),
    ('pushback', 'Danish PM says Greenland belongs to Greenlanders after Trump claim', 1),
    ('us_claim', 'Danish PM says Greenland belongs to Greenlanders after Trump claim', 0),
    ('us_claim', 'Trump jokes Greenland will be 51st state', 1),
    ('us_claim', 'Trump says the United States controls Greenland now', 1),
    ('us_claim', 'Vance: Greenland should be part of the United States', 1),
    ('us_claim', 'Trump says Greenland will become part of America', 1),
    ('us_claim', "Trump calls Greenland the '52nd state'", 1),
    ('us_claim', 'Trump: Grønland bør være amerikansk', 1),
    ('us_claim', "Greenland's leader says island will never be the 51st state, answering Trump", 0),
    ('pushback', "Greenland's leader says island will never be the 51st state, answering Trump", 1),
    ('us_claim', 'Poll: Most Americans say Greenland should not be American', 0),
    ('us_claim', 'Trump says Greenland should control its own minerals', 0),
    ('us_moves', 'Rubio to visit Nuuk next month', 1),
    ('us_moves', 'US to send more troops to Pituffik in January', 1),
    ('us_moves', "Looking back: Vance's visit to Pituffik in January", 0),
    ('us_moves', 'US troops left Pituffik in January, records show', 0),
    ('us_moves', 'Trump envoy Landry arrives in Nuuk', 1),
    ('pushback', 'Greenland belongs to its people, says Nielsen after Trump remarks', 1),
    ('pushback', 'Frederiksen: Grønland tilhører grønlænderne', 1),
    ('pushback', 'Egede tells Trump that Greenland is for Greenlanders', 1),
    ('pushback', 'Trump says Greenland belongs to the United States', 0),
    ('us_claim', 'Trump says Greenland belongs to the United States', 1),
    ('us_claim', 'US controls Greenland airspace under pact, Pentagon says', 0),
    ('us_claim', "Denmark controls Greenland's foreign policy, Trump told", 0),
    ('us_claim', 'Greenland independence is possible but joining the US unlikely, Denmark says', 0),
    ('independence', 'Greenland independence is possible but joining the US unlikely, Denmark says', 1),
    ('us_claim', 'Trump says U.S. needs Greenland for defense; Denmark says no', 1),
    ('pushback', 'Trump says U.S. needs Greenland for defense; Denmark says no', 1),
    ('independence', 'Greenland may become independent but not a US state, Denmark says', 1),
    ('us_claim', 'Greenland may become independent but not a US state, Denmark says', 0),
    ('us_claim', 'Greenland takeover by United States ‘will happen’, Trump predicts', 1),
    ('us_claim', "Trump's threat over Greenland isn't over and done yet, warns Danish foreign minister", 0),
    ('us_force', "Trump's threat over Greenland isn't over and done yet, warns Danish foreign minister", 0),
    ('pushback', "Greenland says 'no thank you' to Trump hospital boat", 1),
    ('pushback', "Greenland rejects Trump's hospital ship proposal, citing existing free healthcare system", 1),
    ('us_moves', 'Trump announces medical mission to Greenland amid strained U.S.-Denmark relations', 1),
    ('pushback', 'Greenland PM says thanks but no thanks to Trump hospital ship offer', 1),
    ('us_offer', 'Greenland PM says thanks but no thanks to Trump hospital ship offer', 0),
    ('us_claim', 'Trump says he will control Greenland after deal is reached. Is he right?', 1),
    ('us_claim', "Trump signs security agreement with Greenland and Denmark, but isn't 'complete' change", 0),
    ('us_claim', 'Trump says US has ‘permanent control’ of Greenland security: Does it?', 1),
    ('pushback', 'Denmark pushes back as Trump touts Greenland oil and mineral deals', 1),
    ('minerals', 'Denmark pushes back as Trump touts Greenland oil and mineral deals', 1),
    ('us_force', 'US and Denmark reach security deal after Trump’s threats to take over Greenland', 0),
    ('us_claim', 'US designs on Greenland unchanged, PM says after meeting Trump envoy', 0),
    ('us_offer', "What are the details of Trump's new Greenland 'deal'? And why did he back down from acquiring the whole Arctic island?", 0),
    ('us_trade', "What are the details of Trump's new Greenland 'deal'? And why did he back down from acquiring the whole Arctic island?", 0),
    ('us_trade', 'Trump told Danish leader he wants Greenland, officials say', 0),
    # The first live scan, Dec 31: a mining firm's press release lit the China line.
    ('china', 'Greenland Mines Calls on Chipmakers to Back New Rare Earth Supply Amid China Export Concerns', 0),
    ('china', 'Greenland Mines Urges Chipmakers to Lock In Non-Chinese Rare Earth Supply as GRML Slips', 0),
    ('china', 'Greenland Mines Urges Chipmakers to Qualify Non-China Rare Earth Sources and Finance New Supply Projects', 0),
    ('minerals', 'Greenland Mines Urges Chipmakers to Lock In Non-Chinese Rare Earth Supply as GRML Slips', 1),
    ('china', "China says US shouldn't use other countries as a 'pretext' to pursue its interests in Greenland", 1),
    ('china', 'Beijing warns US over Greenland bases', 1),
    ('china', 'Chinese state firm bids for Greenland airport work', 1),
    ('china', 'Greenland: China rejects US claims about its Arctic plans', 1),
]

NOW = datetime(2026, 12, 31, 16, tzinfo=timezone.utc)


def art(title, outlet, day, hour=12):
    return {'title': f'{title} - {outlet}', 'source': outlet, 'url': f'https://example.org/{outlet}/{day}',
            'published': f'2026-12-{day:02d}T{hour:02d}:00:00+00:00', 'source_type': 'gnews', 'language': 'eng',
            'description': '', 'body': title.lower()}


WEEK = [
    art("Trump claims US has 'total control' of Greenland under permanent deal", 'Reuters', 25),
    art("Trump claims Greenland deal gives US 'total control'", 'BBC', 25),
    art("Trump repeats false claim that US owns Greenland", 'The Independent', 30),
    art("Trump Claims Greenland Is 'Ours' While Boasting About US Influence", 'Newsweek', 30),
    art("Greenland Denies Trump's Claims of Washington Control", 'DR', 29),
    art("Greenland Says US Does Not Have 'Total Control' of Island, Rejecting Trump", 'AP', 29),
]

fails = 0


def check(name, got, want):
    global fails
    ok = got == want
    fails += not ok
    if not ok or not name.startswith('headline'):
        print('%s %s%s' % ('PASS' if ok else 'FAIL', name, '' if ok else ': got %r want %r' % (got, want)))


def main():
    for line, head, want in HEADLINES:
        check('headline [%s] %s' % (line, head), line in G.read_headline(head), bool(want))
    print('%d headlines read' % len(HEADLINES))

    r = G.read(WEEK, now=NOW)
    row = {x['id']: x for x in r['lines']}
    check('a claim on two outlets is lit', row['us_claim']['state'], 'lit')
    check('one statement counts once', len(row['us_claim']['statements']), 2)
    check('the answer is lit', row['pushback']['state'], 'lit')
    check('no threat is quiet', row['us_force']['state'], 'quiet')
    check('the answer comes first', r['lead'], 'The US again claims Greenland, and Greenland or its allies say no.')
    one = {x['id']: x for x in G.read(WEEK[:1], now=NOW)['lines']}
    check('one outlet is only watched', one['us_claim']['state'], 'watch')
    old = {x['id']: x for x in G.read(WEEK, now=datetime(2027, 1, 20, tzinfo=timezone.utc))['lines']}
    check('old stories leave the line', old['us_claim']['state'], 'quiet')
    check('nothing read is quiet, not an error', G.read([], now=NOW)['lit'], 0)
    check('every line says what it means for four places', {len(x['means']) for x in r['lines']}, {4})
    check('every dated statement has a link', all(x['url'].startswith('https://') and x['date'] for x in r['record']), True)
    check('no raw Greenland budget story is pushback', G.read_headline('Naalakkersuisut presents budget for 2027'), set())

    scan = {'theatre_level': 1, 'actors': {'us_pressure': {'level': 1}}, 'us_pressure_level': 1}
    before = {k: scan[k] for k in ('theatre_level', 'us_pressure_level')}
    G.attach(scan, WEEK, now=NOW)
    mars = G.read([art("Trump says US 'controls' Greenland after Cuba strike", 'A', 30), art('Trump says Greenland is ours after Cuba strike', 'B', 30)], now=NOW)
    check('a US headline is not quoted as the Danish answer on Cuba', 'spoke out' in mars['read'], False)
    check('attach moves no level', {k: scan[k] for k in before}, before)

    # The level rule: words stop at L3, an act is L4.
    def lv(*rows, act=False):
        arts = [art(*x) for x in rows]
        return G.levels(G.read(arts, now=NOW), G.acts(arts, now=NOW))['us_pressure']
    one = [("Trump: We have total control of Greenland", 'Reuters', 30), ("Trump claims Greenland deal gives US 'total control'", 'BBC', 30)]
    threat = [("White House discussing 'options' to acquire Greenland, says military use isn't off the table", 'CNN', 30),
              ("Using military in Greenland 'always an option,' White House says", 'AFP', 30)]
    tariff = [('Trump says 8 EU countries to be charged 10% tariff for opposing US control of Greenland', 'NPR', 30),
              ('Trump announces a 10% tariff on 8 European countries for opposing U.S. control of Greenland', 'PBS', 30)]
    check('L0: home news only', lv(('Greenland opens new airport to lure tourists', 'ORF', 30), ('Naalakkersuisut presents budget', 'KNR', 30)), 0)
    check('L1: one claim', lv(*one), 1)
    check('L1: one outlet is not enough', lv(one[0]), 0)
    check('L2: this week', G.levels(G.read(WEEK, now=NOW)), {'us_pressure': 2, 'greenland_inuit': 2, 'denmark_nato': 0})
    check('L1: two claims and nobody answers', lv(*[x for x in [("Trump claims US has 'total control' of Greenland under permanent deal", 'Reuters', 25),
          ("Trump claims Greenland deal gives US 'total control'", 'BBC', 25), *one]]), 1)
    check('L3: a threat of force', lv(*threat), 3)
    check('L3: a threat of force and tariffs is still words', lv(*threat, *tariff), 3)
    acts = [('US troops seize Nuuk airport in Greenland', 'Reuters', 30), ('US seizes Greenland airport as Denmark protests', 'BBC', 30)]
    check('L4: an act on two outlets', lv(*acts), 4)
    check('an act on one outlet is not L4', lv(acts[0]) < 4, True)
    for head in ('Danish PM warns NATO ends if US seizes Greenland', 'Trump threatens to seize Greenland', 'What happens if the US invades Greenland?',
                 'Trump says tariffs over Greenland will take effect Feb. 1', 'Denmark rules out Article 4 over Greenland for now',
                 'Trump claims US seized control of Greenland talks', 'US takes over Greenland weather station under pact',
                 'US occupied Greenland in 1941', 'US Marines enter Nuuk for joint drill', 'Trump tariffs on EU begin, Greenland exporters worry',
                 'American troops land in Nuuk for exercise with Danish forces in Greenland', 'US soldiers enter Nuuk airport for Arctic training in Greenland',
                 'US forces occupied Greenland during World War II', 'US tariffs on China take effect as Greenland talks go on',
                 'EU tariffs on US goods begin, Greenland exempt', 'US Marines land at Nuuk airport in Greenland at Denmark\'s invitation',
                 'Sanctions on Russia in force, Greenland fish trade shifts', 'Denmark calls for NATO talks on Greenland drills'):
        check('headline not an act: ' + head, G.is_act(head), False)
    for head in ('US tariffs over Greenland take effect', 'US tariffs on Denmark over Greenland take effect', 'US tariffs on eight allies for opposing Greenland takeover begin',
                 'Greenland tariffs kick in for eight European allies', 'US troops seize Nuuk airport in Greenland without consent', 'US seizes Greenland airport days after Vance visit',
                 'US annexes Greenland, tears up agreement', 'US invades Greenland overnight', 'Denmark invokes Article 4 over Greenland', 'US annexes Greenland', 'American forces occupy Nuuk in Greenland'):
        check('headline an act: ' + head, G.is_act(head), True)

    # One paper, one count.
    check('one paper under two names is one outlet', len({G._paper(x) for x in ('crooksandliars.com', 'Crooks and Liars', 'www.crooksandliars.com:443')}), 1)
    check('The Independent is Independent', G._paper('The Independent'), G._paper('independent.co.uk'))
    check('two papers stay two', G._paper('Sermitsiaq') != G._paper('KNR'), True)
    check('a claim in one paper under two names does not count', lv(("Trump Boasts, 'We Got Greenland'", 'crooksandliars.com', 30), ("Trump Boasts, 'We Got Greenland'", 'Crooks and Liars', 30)), 0)

    # Claims count for 30 days.
    def at(day, month=1, year=2027):
        return datetime(year, month, day, 16, tzinfo=timezone.utc)
    saved = G.remember(G.read(WEEK, now=NOW), None, now=NOW)
    check('the three December claims are remembered', [G.claim_day(c) for c in saved], ['December 15', 'December 24', 'December 29'])
    check('the same claim is not saved twice', len(G.remember(G.read(WEEK, now=NOW), saved, now=NOW)), 3)
    quiet = lambda d: G.levels(G.read([], now=d), claims=G.remember(G.read([], now=d), saved, now=d))['us_pressure']
    check('January 2, no new claim: L2 stays', quiet(at(2)), 2)
    check('January 22: L2 stays', quiet(at(22)), 2)
    check('January 25: one claim left, L1', quiet(at(25)), 1)
    check('January 30: 30 quiet days, L0', quiet(at(30)), 0)
    new = [art('Trump says Greenland is ours', 'Reuters', 31, 13), art("Trump: We have total control of Greenland", 'BBC', 31, 14)]
    late = [{**x, 'published': '2027-01-20T13:00:00+00:00'} for x in new]
    check('a new claim on January 20 is added', len(G.remember(G.read(late, now=at(20)), saved, now=at(20))), 3)
    check('and L2 lasts past January 25', G.levels(G.read([], now=at(26)), claims=G.remember(G.read(late, now=at(26)), saved, now=at(26)))['us_pressure'], 2)
    never = [{**c, 'answered': False} for c in saved]
    check('claims that nobody answers stay at L1', G.levels(G.read([], now=at(2)), claims=never)['us_pressure'], 1)
    check('a broken saved list is not an error', isinstance(G.remember(G.read([], now=NOW), ['x', {'first': 'bad'}], now=NOW), list), True)
    held = G.attach({}, [], now=at(5), claims=G.remember(G.read([], now=at(5)), saved, now=at(5)))['statement_lines']
    check('a quiet week says why the level holds', held['read'].startswith('The level counts US claims for 30 days.'), True)

    # Two stories must not add up to a rumor that neither of them reports.
    heads = lambda *t: {'rumint_articles': [art(x, 'Reuters', 30) for x in t]}
    check('no rumor from two unrelated stories', I._score_rumint(heads('Greenland deal takes effect soon', 'Nuuk talks on fishing quotas end'))['band'], 'off')
    check('a real rumor still shows', I._score_rumint(heads('Trump wants to buy Greenland', 'Secret Greenland talks reported in Washington'))['band'], 'active')

    print('%d failed' % fails)
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
