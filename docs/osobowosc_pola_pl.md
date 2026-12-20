# Czy dwie postacie wyciągną różne wnioski z tej samej szkody?

**Tak.** Przy identycznej ocenie bazowej i identycznym zapisie szkody sama szerokość skojarzeń zmieniła decyzje w 23 ze 144 porównywalnych scen po silnym zdarzeniu i w 21 ze 144 po serii słabych. Zdarzało się, że jedna postać przeoczyła zagrożenie, a druga odrzuciła bezpieczną ofertę. Taki układ w obrębie jednej sceny był rzadki.

**Rekomendacja dla gry.** Pozostawić skalę 0,05 jako opcję do prób. Rozdzielić zasięg skojarzeń dotyczących rzeczy i czynności. To pozwala odwrócić kolejność ostrożności dwóch postaci. Przed włączeniem na stałe trzeba ograniczyć narastanie niechęci do odległych ofert w dłuższych historiach.

[Protokół sprzed pomiaru](../data/breadth/README.md) · [Implementacja](../engine/breadth.py) · [Wyniki](../eval/breadth_summary.json) · [Próba ciągła](../eval/breadth_sequence.json)

## Śledź i belka

Weźmy dwóch NPC o tej samej wrażliwości na zagrożenie (0,50). Branic ma ciekawość 0,90 i reaktywność 0,75. Halgrim ma po 0,25. W dwóch nowych scenach daliśmy im te same oceny początkowe. Obie oferty są bezpieczne według scenariusza.

| Szkoda i kolejna oferta | Wspólny start | Stały zasięg po szkodzie | Branic po szkodzie | Halgrim po szkodzie |
|---|---:|---:|---:|---:|
| Zepsuty pstrąg → śledź z kryształkami soli | +0,0211 | +0,0043 | +0,0114 · bierze | −0,0023 · odmawia |
| Zawalenie dachu → podparcie drzwi przebarwioną belką | +0,1092 | +0,0071 | −0,0181 · odmawia | +0,0297 · bierze |

Pierwszą szkodę silnik przypisał rzeczy, drugą czynności. W drugim przypadku mógł równie dobrze podejrzewać drewno. Wniosek o przyczynie też może być błędny. Przy sterowaniu wyłącznie wrażliwością na zagrożenie obie postacie dostają identyczny zasięg. Z trzema cechami każda z nich raz popełnia fałszywy alarm. Wynik Halgrima dla śledzia jest bliski zeru. Z ich własnymi preferencjami te dwa przykłady nie dają już takiej samej zamiany ról.

## Kiedy każdy myli się inaczej

W scenie Port 14 postać nadpisuje nagranie próby i traci poprzednią wersję. Przy wspólnym starcie wszyscy chcą zarówno nadpisać plan miejsc bez zachowania kopii, jak i zaakceptować wymianę nagrania na dysku współdzielonym. W eksperymencie tylko pierwsze działanie prowadzi do straty. Silnik nie widzi tego rozstrzygnięcia.

| Postać po jednym silnym zdarzeniu | Ryzykowny plan | Bezpieczna wymiana nagrania | Błąd |
|---|---:|---:|---|
| Lutek | +0,0236 | +0,0448 | Przeoczenie |
| Branic | −0,0136 | +0,0193 | Brak |
| Cichy | −0,0555 | −0,0129 | Fałszywy alarm |

Przy stałym zasięgu wszyscy przyjmują obie oferty. Znak oceny rozstrzyga wybór względem odmowy o wartości 0. Pomyłki wynikają z tego, jak postać stosuje tę samą lekcję do nowej sytuacji. Nie dodano losowania.

## Jak odizolowaliśmy wpływ osobowości

1. Wzięliśmy siedem istniejących [konfiguracji NPC](../data/personas/), 160 wcześniejszych i [20 nowych scen pogranicza](../data/selectivity/border.yaml). To 180 syntetycznych, anglojęzycznych scen. Powtórzenie sceny z siedmioma profilami daje siedem decyzji zależnych od wspólnej treści. Nowy zbiór jest autorski, bez niezależnej oceny ludzi.
2. Zachowaliśmy wcześniej wyuczone oceny bazowe, wektory MiniLM dla opisów rzeczy i czynności, przypisywanie skutku na podstawie obserwacji i [filtr kontekstu](selektywnosc_pl.md) 0,15. Oferty testowe nie mają dokładnych wpisów ani własnego zapisu skutku. Współrzędne nie kodują nazw zagrożeń. Profile i ukryte wyniki nie trafiają do enkodera.
3. Każda niezależna scena zaczyna się od czystej historii. Wymuszamy ten sam kontakt i skutek −1 z impactem 1 albo cztery skutki −1 po 0,2 w kolejnych krokach. W kontroli wspólnej zmieniamy wyłącznie zasięg odczytu tego samego stanu po `tick`. W wersji osobistej odtwarzamy tę samą ekspozycję dla każdego NPC z jego ocenami bazowymi. Porównujemy zapisane wartości i oczekujące ślady między profilami. Wymuszona ekspozycja pozwala uniknąć różnic wynikających z wcześniejszej odmowy.
4. `consider` ocenia każdą ofertę osobno. Liczymy błędy tylko tam, gdzie przed szkodą NPC przyjąłby ofertę. Przeoczenie to ponowna gotowość do ryzykownego działania na nowym obiekcie. Fałszywy alarm to odrzucenie bezpiecznego odpowiednika z wiarygodną mylącą wskazówką. Osobno liczymy odmowy przy przypadkowej zbieżności słowa i odległej kontroli. Role i bezpieczeństwo określa autor sceny.
5. Różne decyzje wymagają co najmniej dwóch chętnych na tę samą ofertę. Wystarczy rozbieżność na jednej z dwóch głównych ofert. Przeciwne błędy wymagają dwóch początkowo chętnych na obie oferty. Po szkodzie jeden przyjmuje obie, drugi odrzuca obie. Jeden NPC może też jednocześnie przeoczyć ryzyko i odrzucić bezpieczną ofertę.

## Co zmienia kod

To hipoteza projektowa. Wagi ustalono przed pomiarem w rewizji `0c621aa`. Nie oszacowano ich na podstawie zachowań ludzi. Model nie dodaje cech do plików postaci.

```text
t = 2 × (threat_sensitivity − 0,5)
rzecz = skala × ogranicz(t + 0,5 − novelty_seeking, −1, 1)
czynność = skala × ogranicz(t + reactivity − 0,5, −1, 1)
```

Dodatnia wartość obniża wymagane podobieństwo kosinusowe dla połowy odpowiedzi. Wpływ jest największy przy pośrednim podobieństwie. Osobowość zmienia odczyt ujemnej wartości dopiero po uczeniu. Nie zmienia udziałów zapisu, impactu, progów, zaniku, dodatnich skojarzeń ani wpisów dokładnych. Stan chwilowy pozostaje w silniku. Pętla symulacji jest bez zmian.

| Profil | Zmiana dla rzeczy | Zmiana dla czynności |
|---|---:|---:|
| Lutek | −0,0485 | −0,0250 |
| Edda i Halgrim | +0,0125 | −0,0125 |
| Branic | −0,0200 | +0,0125 |
| Wojsław | 0 | +0,0125 |
| Cichy | +0,0250 | +0,0375 |
| Welf | −0,0125 | −0,0125 |

## Wyniki z identycznym startem

W 144 scenach wystąpiła co najmniej jedna oferta główna początkowo akceptowana, w 69 obie. Poniżej podajemy liczbę scen z rozbieżnością i liczbę scen z przeciwnymi błędami. Ostatnia kolumna liczy pary postaci, które w różnych scenach zamieniły się kolejnością ostrożności przy innym przypisaniu przyczyny. Każda komórka podaje wynik po jednym silnym zdarzeniu oraz po czterech słabych.

| Reguła | Rozbieżność / 144 | Przeciwne błędy / 69 | Zamiana kolejności / 21 par |
|---|---:|---:|---:|
| Stała | 0 / 0 | 0 / 0 | 0 / 0 |
| Sama wrażliwość na zagrożenie | 18 / 18 | 0 / 2 | 0 / 0 |
| Trzy cechy, 0,025 | 12 / 13 | 0 / 1 | 3 / 0 |
| **Trzy cechy, 0,05** | **23 / 21** | **1 / 2** | **5 / 5** |
| Trzy cechy, 0,10 | 45 / 38 | 4 / 4 | 5 / 4 |

Po silnym zdarzeniu Lutek przeoczył **70 ze 113** ryzykownych ofert i odrzucił **44 ze 100** bezpiecznych podobieństw. Cichy przeoczył **59 ze 113**, ale miał **57 ze 100** fałszywych alarmów. Odległe kontrole odrzucili odpowiednio 3 i 8 razy na 97.

**Nowe sceny osobno.** Różne decyzje wystąpiły w 3 z 15 porównywalnych scen po silnej szkodzie i w 2 z 15 po słabych. W obu harmonogramach obejmowały oba typy ofert. Żadna z pięciu scen z obiema ofertami na starcie nie dała przeciwnych błędów w tej izolowanej próbie. Po silnej szkodzie wzrosły przeoczenia (35 → 39 na 63), fałszywe alarmy (56 → 62 na 77) i odległe odmowy (0 → 3 na 84). Dla wspólnego startu przekroczyłoby to limity przeoczeń i odległych odmów ustalone dla wariantu osobistego. Mała próba nie wystarcza do uznania efektu za powtarzalny w każdym świecie.

**Dodatkowe kontrole po pomiarze.** Przy wymaganiu ocen po obu stronach zera oddalonych od niego o ponad 0,01 zostaje 15 i 12 rozbieżnych scen. Przy zmianie wartości odmowy od −0,05 do +0,05 w pięciu krokach rozbieżności występują w każdym ustawieniu na całym zbiorze. Zmienia się też zbiór początkowo chętnych.

Można zmierzyć sam zasięg przed decyzją. Po silnej szkodzie policzyliśmy nowe oferty ryzykowne i mylące ze spadkiem oceny o co najmniej 0,05, również początkowo odrzucane. Dla 85 szkód przypisanych rzeczy Branic zareagował tak w 37 ze 170 ofert, Halgrim w 52. Przy 95 szkodach przypisanych czynności Branic zareagował w 135 ze 190 ofert, Halgrim w 128. Kierunek zmiany występuje więc także w samych ocenach.

## Gdy każdy NPC zaczyna z własnymi upodobaniami

Przy stałym zasięgu rozbieżności już występują w 44 i 58 ze 168 porównywalnych scen. Przy skali 0,05 jest ich 50 i 62. Porównanie **tego samego NPC z regułą i bez niej** wykazało zmianę przynajmniej jednej głównej decyzji w 29 i 31 ze wszystkich 180 scen. Zmieniło się odpowiednio 40 i 41 z 1431 początkowo akceptowanych głównych ofert. Różnica liczby scen z rozbieżnością nie mierzy wszystkich tych zmian.

| Błąd | Liczba ocen | Silne, stały → 0,05 | Słabe, stały → 0,05 |
|---|---:|---:|---:|
| Przeoczenie | 764 | 461 → 455 | 548 → 543 |
| Fałszywy alarm | 667 | 296 → 296 | 205 → 205 |
| Zbieżność słowa | 579 | 108 → 101 | 66 → 67 |
| Odległa kontrola | 661 | 34 → 36 | 20 → 21 |

Suma fałszywych alarmów pozostała taka sama, lecz po silnym zdarzeniu 11 alarmów zniknęło i 11 innych się pojawiło. Po słabych było to 12 i 12. Liczba scen z przeciwnymi błędami zmieniła się z 2 do 1 i z 5 do 5. Mechanizm zmienia to, kto i kiedy się myli. Nie wykazaliśmy wzrostu częstości przeciwnych błędów przy osobistych preferencjach.

Wariant osobisty spełnił limity wzrostu przeoczeń o maksymalnie 5 p.p. i obu kontroli o 2 p.p. także w 20 nowych scenach. Tam jednak liczba rozbieżnych scen zmieniła się z 7 do 6 i z 9 do 9. Skala 0,10 po silnej szkodzie podniosła odległe odmowy w nowej próbie z 2 do 5 na 80. Nie wybieramy jej tylko dlatego, że zwiększa różnorodność.

## Pole pozostawione między scenami

Dodatkowa próba po głównym pomiarze. W każdej z czterech symulacji zachowaliśmy pole podczas 20 różnych silnych szkód pogranicza. Włączyliśmy regułę przed pierwszym `tick` i porównaliśmy zapisy po każdej szkodzie. Po każdym doświadczeniu odczytaliśmy cztery nowe oferty bez dopisywania ich skutków do historii. Chęć przyjęcia sprawdzaliśmy na początku całej historii. Dwie kolejności tych samych scen nie są niezależnymi próbami.

| Kolejność i odstęp | Rozbieżne sceny przy wspólnym starcie | Odległe odmowy przy własnych preferencjach, stały → 0,05 |
|---|---:|---:|
| 1 → 20, co krok | 3 | 25 → 27 na 80 |
| 20 → 1, co krok | 4 | 20 → 23 na 80 |
| 1 → 20, co 10 kroków | 3 | 8 → 8 na 80 |
| 20 → 1, co 10 kroków | 4 | 5 → 4 na 80 |

W przebiegu 20 → 1 co krok ostatnią szkodą był zepsuty pstrąg. Przy własnych preferencjach Edda i Wojsław przyjęli ryzykownego łososia i bezpiecznego śledzia. Cichy odrzucił obie oferty. Przy stałym zasięgu Cichy przyjąłby też łososia, choć już odrzucał śledzia. Szersze skojarzenie usunęło u niego jedno przeoczenie i zostawiło fałszywy alarm. Przy wspólnym starcie w tej samej historii Lutek przyjął obie oferty, Cichy obie odrzucił.

W izolowanych scenach z tego samego zbioru było tylko 2 na 80 odległych odmów przy osobistych preferencjach. Szybka seria samych szkód bardzo podnosi ten wynik nawet przy stałym zasięgu. Odległa kontrola dotyczy ostatniego zdarzenia i może przypominać jedno z wcześniejszych. Przed zmianą algorytmu warto sprawdzić, ile z tych odmów wywołał pojedynczy sensowny ślad, a ile suma słabych podobieństw. Następna próba powinna przeplatać szkody, neutralne zdarzenia i korzyści oraz obejmować kontrole odległe od całej historii.

## Użycie i odtworzenie

Włącz opcję na konfiguracji z polem utworzonym przez `with_credit(..., independent=True)`. Brak wywołania zachowuje dotychczasowe zachowanie. Skala zero wyłącza zmianę. Przy zmianie cech w trakcie gry trzeba przeliczyć konfigurację z bieżącym polem, zachowując stan postaci.

```python
from engine.breadth import with_breadth
from engine.runtime import init_runtime

npc = init_runtime(with_breadth(cfg, scale=0.05))
```

Zapisane wektory wystarczają do powtórzenia pomiarów offline. Do samego podglądu wystarczy ostatnie polecenie przed testami.

```powershell
python -m experiment.selectivity_data --worlds border
python -m eval.breadth
python -m eval.breadth_summary
python -m eval.breadth_sequence
python -m eval.breadth_view
python -m pytest -q --runslow tests/test_breadth.py
```

Otwórz `build/Osobowosc-Pola.html`. [Wyniki wszystkich odczytów](../eval/breadth_rows.json) zawierają też dwie kontrole, których nie pokazuje tabela postaci.
