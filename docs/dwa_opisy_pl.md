# Czy dwa opisy lepiej przewidują decyzje NPC?

**W większej próbie połączenie opisu przedmiotu i działania nie dało wyraźnej przewagi nad samym działaniem.** U Branica i Halgrima zmieniło 23 ze 192 decyzji. Naprawiło 11 pomyłek i wprowadziło 12 nowych. Przy uczeniu w grze dodatkowy opis wzmacniał niektóre skojarzenia z przedmiotami. Nadal przeważał wpływ podobieństwa działań.

## Dwie decyzje Halgrima

**Dzwon, scena 43.** Halgrim ma pociągnąć postrzępioną linę albo najpierw obejrzeć wygięty gwóźdź podtrzymujący bloczek. Model z samym działaniem wybrał pociągnięcie. Po dodaniu opisu przedmiotu wybrał oględziny, zgodnie ze wzorcem. Dwa najsilniejsze skojarzenia dla pociągnięcia dotyczyły relikwii z naderwanym paskiem. Podparcie przedmiotu od spodu miało wartość dodatnią, niesienie go za pasek ujemną. Ich wpływy niemal się zniosły.

**Grzyby, scena 74.** Halgrim ma przejść po chwiejnej desce za doświadczonym zbieraczem albo pozostać przy kilku grzybach po swojej stronie. Sam opis działania skłaniał go do pozostania. Po dodaniu percepcji wybrał przejście. Wzorzec zakładał pozostanie. Aż 62,4% wagi dla przejścia przypadło na skojarzenie z podtrzymywaniem relikwii na wozie obok dobosza. Wartość tego skojarzenia wynosiła +0,198. Model połączył odległe fabularnie sytuacje. Sama waga pozwala ustalić, które wspomnienie wpłynęło na decyzję. Nie wyjaśnia, dlaczego enkoder umieścił te opisy blisko siebie.

Dla gry istotne jest, czy pomyłka daje się zrozumieć z perspektywy postaci. Ten eksperyment mierzy zgodność wyborów z syntetycznym wzorcem. Wiarygodność pomyłek wymaga osobnej oceny graczy lub scenarzystów.

## Większa próba

Do wcześniejszych 48 par treningowych dołączyliśmy 44 wykorzystane wcześniej do testów. W nowej próbie służą wyłącznie rozwojowi modeli. Wszystkie cztery warianty przeszły ten sam proces uczenia i walidacji. Zestaw testowy zawiera wyłącznie nowe sceny. Odpowiedzi Branica i Halgrima nie uczestniczyły w uczeniu ani w doborze parametrów.

| Część | Pary scen | Liczba ocen wyboru |
| --- | ---: | ---: |
| Trening | 92 | 460 od 5 postaci |
| Walidacja | 16 | 80 od tych samych postaci |
| Nowy test, główny wynik | 96 | 192 od 2 pominiętych postaci |
| Te same sceny, wynik pomocniczy | 96 | 480 od 5 znanych postaci |

Trzy sesje AI przygotowały po 32 pary i oceny na podstawie tych samych siedmiu fikcyjnych profili. Inne sesje AI przygotowały teksty na podstawie samych par, bez głosów, nazw postaci czy prognoz. Wcześniejsze parafrazy działań pozostały w zbiorze rozwojowym. Opisywane alternatywy mają znaczenie dla sposobu przygotowania tekstu. Żaden opis z nowych scen nie powtarza dosłownie opisu treningowego. 672 odpowiedzi to siedem ocen każdej z 96 sytuacji. To wciąż siedem postaci i jeden rodzaj syntetycznego źródła.

## Jak połączyliśmy opisy

Każdy przedmiot lub sytuacja ma opis postrzeganych cech oraz ogólniejszy opis działania. Każdy tekst osobno przechodzi przez zamrożony MiniLM do 384 wymiarów. Dla wektorów jednostkowych łączymy `sqrt(w) × percepcja` oraz `sqrt(1 − w) × działanie` w jeden wektor 768-wymiarowy. Podobieństwo cosinusowe staje się średnią ważoną obu podobieństw. Nazwy osi i oceny obiektów nie wchodzą do wektorów.

Na walidacji udział percepcji równy 25%, 50% i 75% dawał kolejno błąd 0,2368, 0,2402 i 0,2385. Spośród tych trzech wybraliśmy **25% percepcji i 75% działania**. Sam opis działania na walidacji dał 0,2307. Wariant łączony testowaliśmy jako sprawdzian hipotezy. Nie został ustawiony jako domyślny. Wagi dotyczą podobieństwa przed zastosowaniem jądra pola. Nie gwarantują takiej samej proporcji wpływów na każdą decyzję.

Każdy wariant ma własne parametry dobrane tą samą procedurą. Wyniki porównują całe dopasowane modele. Wykorzystaliśmy [metodę uczenia na parach](uczenie_pola_pl.md), 184 miejsca w pamięci, dziesięć istniejących cech NPC i standardowy odczyt pola. Uczymy wartości wspólne i poprawki związane z cechami. Pętla symulacji, stan chwilowy, selektor i zapis indywidualnej pamięci pozostają bez zmian. Badanie izoluje samą preferencję między dwiema możliwościami.

## Wynik dla postaci spoza treningu

Główną miarą był błąd Briera. Mniej znaczy lepiej. Stała odpowiedź 0,5 daje błąd 0,25. Poparcie dla A to połowa sumy 1 i różnicy ocen A oraz B ograniczonej do przedziału od −1 do 1. Jest to umowna skala, bez kalibracji prawdopodobieństwa.

| Wariant | Trafienia / 192 | Trafność | Brier |
| --- | ---: | ---: | ---: |
| Pełne zdanie fabularne | 106 | 55,2% | 0,25591 |
| Sama percepcja | 99 | 51,6% | 0,25861 |
| Samo działanie | 104 | 54,2% | 0,24859 |
| Połączenie | 103 | 53,6% | 0,24849 |
| Połączenie bez cech osobowości | 97 | 50,5% | 0,25266 |
| Połączenie z zamienionymi profilami | 101 | 52,6% | 0,25627 |

Poprawa błędu względem samego działania wyniosła **0,00010**. Połączenie wygrało w sześciu z dwunastu tematów. W 10 000 losowań całych tematów ze zwracaniem środkowe 95% różnic mieściło się od −0,00386 do +0,00410. Po pominięciu po jednym temacie różnica zmieniała znak. Tematy są zależne od stylu autorów, a wyniku nie można przenieść na populację ludzi.

Dla Branica liczba trafień wzrosła z 51 do 55 na 96. Dla Halgrima spadła z 53 do 48. W 53 scenach postacie według wzorca powinny zdecydować inaczej. Zarówno samo działanie, jak i połączenie poprawnie odtworzyły obie różne odpowiedzi tylko w 9 takich scenach.

| Temat | Działanie / 16 | Połączenie / 16 |
| --- | ---: | ---: |
| Woda ze źródła | 7 | 9 |
| Narzędzia | 10 | 10 |
| Księgi | 8 | 7 |
| Góry | 7 | 9 |
| Zapasy zimowe | 7 | 8 |
| Warta | 7 | 7 |
| Kąpiel | 6 | 6 |
| Garncarstwo | 13 | 10 |
| Ogrzewanie podczas burzy | 11 | 10 |
| Zbieranie grzybów i owoców | 6 | 5 |
| Przesyłka | 13 | 13 |
| Turniej | 9 | 9 |

Dla pięciu znanych profili łączenie poprawiło wynik z 253/480 do 259/480. Po połączeniu wszystkich siedmiu profili trafność wynosi 362/672, czyli 53,9%. Błąd 0,25083 jest nieco większy niż dla stałej prognozy 0,5. Wcześniejszy wynik 64,6% pochodził z innych scen i z mniejszej próby.

**Dodatkowa kontrola liczby danych.** Na tych samych nowych scenach poprzedni model działania uczony na 48 parach trafił 101/192. Po rozszerzeniu do 92 par trafił 104/192. Wariant łączony z tą samą proporcją opisów i osobnym doborem parametrów na walidacji uzyskał 109/192 przy 48 parach i 103/192 przy 92 parach. To porównanie wykonaliśmy po obejrzeniu wyników. Zmieniły się także tematy treningowe i w jednym wariancie siła regularyzacji. Nie można z tego wywnioskować, że większy zbiór sam w sobie szkodzi.

## Co się przenosi po złym doświadczeniu?

W ośmiu oddzielnych scenariuszach dla obu postaci silnik otrzymał jeden wymuszony skutek. Każda próba miała trzy niezależne przebiegi z tego samego stanu początkowego. Uruchomiliśmy jeden krok bez informacji, jeden ze złym skutkiem i jeden z dobrym skutkiem. Mierzymy, o ile po złym skutku spada ocena w skali od −1 do +1 względem przebiegu bez informacji. Nie przekazujemy decyzji testowych jako nagród ani kar.

| Oceniana sytuacja | Percepcja | Działanie | Połączenie |
| --- | ---: | ---: | ---: |
| Dokładnie to samo doświadczenie | 0,14332 | 0,20837 | 0,18900 |
| Podobny przedmiot i działanie | 0,06943 | 0,06427 | 0,07880 |
| Tylko podobny przedmiot | 0,10710 | 0,00113 | 0,00962 |
| Tylko podobne działanie | 0,00154 | 0,11253 | 0,10950 |
| Odległa sytuacja | 0,00102 | 0,00031 | 0,00014 |

To średnie z 16 przebiegów dla każdego wariantu. Kilka bardzo silnych skojarzeń wyraźnie podnosi średnie. W połączonym polu mediana spadku przy samym podobieństwie przedmiotu wyniosła 0,00104, a przy samym podobieństwie działania 0,01863. Działania zwykle przenoszą więcej, lecz siła efektu zależy od konkretnej sceny.

**Wino Branica.** Po złym skutku wypicia czerwonego wina o zapachu wilgotnej słomy ocena tej samej sytuacji spadła o 0,371. Ocena spróbowania obcego, kwaśno pachnącego wywaru spadła o 0,310. Przy oddaniu zamkniętego dzbana z podobnie pachnącym winem spadek wyniósł 0,055. Ocena zaniesienia paczki znajomą ulicą zmieniła się o mniej niż 0,0001. Pokazuje to mechanizm przenoszenia skojarzenia. W tych próbach nie mamy wzorca określającego prawidłową siłę zmiany.

## Wniosek dla silnika

Warto pozostawić oba rodzaje informacji dostępne. Stała mieszanka nie uzasadnia zastąpienia dotychczasowego modelu. Najbardziej użyteczny następny sprawdzian dotyczy **przyczyny złego doświadczenia**. Po tej samej kolacji NPC może zachorować po napoju albo zostać publicznie upokorzony przez gospodarza. W pierwszym przypadku warto sprawdzić zmianę oceny podobnego napoju w innym miejscu, w drugim zmianę oceny ponownej wizyty u gospodarza. Obecna aktualizacja wysyła jeden sygnał do skojarzeń całej sytuacji, więc sama nie rozdziela tych przyczyn.

## Odtworzenie

Z katalogu repozytorium z Pythonem 3.11+, PyYAML i NumPy. Wektory i parametry są zapisane lokalnie. Odbudowa tekstowych embeddingów przez dodatkowe `--embed` wymaga modelu w lokalnej pamięci podręcznej.

```powershell
python -m experiment.dual_data
python -m experiment.fit_dual
python -m eval.dual_pilot
python -m eval.dual_live
python -m eval.dual_check
python -m eval.dual_trace 74 --profile halgrim
python -m pytest -q --runslow tests/test_dual_views.py
```

[Protokół i dane](../data/dual/README.md) · [Łączenie opisów](../engine/semantic.py) · [Dopasowanie](../experiment/fit_dual.py) · [Wszystkie prognozy](../eval/dual_results.json) · [Zmiany pamięci](../eval/dual_live_results.json)
