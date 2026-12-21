# Atlas pola skojarzeń

**Czy postać może zareagować na coś, czego jeszcze nie doświadczyła?** W tym eksperymencie Edda i Lutek oceniają piwiarnię (alehouse) na +0,242. Po jednym silnym negatywnym doświadczeniu w tawernie Edda wycenia piwiarnię na −0,029, a Lutek na +0,030. Przy wartości odmowy 0 ich decyzje są przeciwne. W historii obojga jest tylko tawerna. Różnicę wywołuje szerokość przenoszenia negatywnych skojarzeń, ustawiona jako hipoteza projektowa. Oba wyniki są blisko progu, więc zmiana alternatywy może odwrócić wniosek.

## Co można uruchomić

W katalogu projektu wykonaj `python -m eval.atlas`. Powstanie plik `build/Atlas-pola.html`. Gotowy atlas działa też bez Pythona w przeglądarce offline. Wyszukiwarka przyjmuje angielskie nazwy i identyfikatory. Podgląd odtwarza pojedynczą serię doświadczeń od zera według reguł silnika dla jednej aktywnej kotwicy. Można zmienić postać, źródło, znak i częstość. Pełne sekwencje wielu doświadczeń obsługuje Python.

| Zakres | Odrębne znaczenia | Przykłady |
|---|---:|---|
| Czynności | 1 498 | taniec, wspinaczka, pieczenie |
| Jedzenie i napoje | 1 050 | chleb, kiszona kapusta, miód pitny |
| Miejsca | 888 | tawerna, kuźnia, las |
| Ludzie i role | 700 | kupiec, sąsiad, karczmarz |
| Wygląd i gesty | 492 | blizna, uśmiech, kaptur, naszyjnik |
| **Razem** | **4 628** | różne identyfikatory znaczeń i różne nazwy |

Dochodzą 143 obserwacje z [prób sensorycznych](pole_poczatkowe_pl.md) i 50 [opisów postaci](../data/atlas/portraits.txt). Łącznie 4 821 bodźców. Niektóre odrębne znaczenia są sobie bardzo bliskie. Słownik obejmuje też współczesne pojęcia. Nie każde pasuje do każdej gry.

W dwóch opisach karczmarz podaje kubek. Gdy się uśmiecha, odczyt wynosi +0,462, gdy marszczy brwi, −0,613. To prognozy modelu dla całych zdań. Model może uogólniać uprzedzenia językowe. Wygląd i rola trafiają do oceny bodźca. Zaufanie, szacunek i uraza wobec konkretnej osoby pozostają w oddzielnym mechanizmie relacji. Gra powinna podawać tylko widoczne lub znane informacje. Przykładowo rola złodzieja ma sens dopiero po jej ujawnieniu.

## Jak powstała wspólna baza

1. [Princeton WordNet 3.0](https://wordnet.princeton.edu/) dostarcza znaczeń i definicji. [Skrypt wyboru](../experiment/atlas_words.py) korzysta z hierarchii znaczeń, częstości i ręcznego wyboru sensu części słów świata gry. Każde znaczenie ma jeden identyfikator. Klasy służą wyborowi materiału i filtrowaniu w interfejsie. Współrzędne 384-wymiarowego MiniLM pozostają nienazwane.
2. Ze zbioru [Scott i in., The Glasgow Norms](https://link.springer.com/article/10.3758/s13428-018-1099-3) po pozostawieniu jednowyrazowych zapisów alfabetycznych i ujednoliceniu wielkości liter zostało 4 681 haseł. Korzystam z oceny przyjemności słowa VAL, przeskalowanej jako (VAL − 5) / 4. To miara odbioru słów. Nie mierzy prawdopodobieństwa konkretnej decyzji ani rodzaju emocji.
3. [Regresja grzbietowa](../experiment/atlas_fit.py) uczy się na 2 912 słowach. Na 728 innych wybiera siłę regularyzacji spośród sześciu wartości. Najlepszy wynik dało λ = 1. Po połączeniu tych zbiorów test obejmuje wszystkie 1 041 odłożonych słów pasujących do katalogu. Rozdzielone są dokładne nazwy, więc formy pokrewne mogą przechodzić między zbiorami. Test dotyczy regresji nad gotowym embeddingiem. Po teście model użytkowy dopasowano do całych 4 681 ocen.
4. Odczucie startowe wyznacza znormalizowane połączenie wektorów nazwy (65%) i nazwy z definicją (35%). Dla opisów postaci wejściem jest całe zdanie. Warianty sensoryczne zachowują oceny wcześniejszego modelu potraw i cech. W czasie gry dla podobieństwa stosuję większą wagę definicji (80%). Ten wybór jest eksperymentalny.

| Próba | N | Błąd stałej średniej | Błąd modelu | Korelacja Pearsona |
|---|---:|---:|---:|---:|
| Wszystkie | 1 041 | 0,237 | 0,165 | 0,723 |
| Czynności | 615 | 0,249 | 0,167 | 0,755 |
| Jedzenie | 101 | 0,197 | 0,139 | 0,635 |
| Miejsca | 117 | 0,215 | 0,163 | 0,613 |
| Ludzie i role | 144 | 0,269 | 0,192 | 0,689 |
| Wygląd i gesty | 64 | 0,150 | 0,121 | 0,728 |

Błąd oznacza średnią wartość bezwzględną różnicy względem oceny z badania. Punkt odniesienia to jedna średnia z puli uczącej. [Pełne wyniki](../data/atlas/evaluation.json) pokazują też wybór regularyzacji. Największa niepewność dotyczy przeniesienia ocen słów na konkretne sytuacje. W teście nie ma niezależnych ludzkich ocen 50 portretów. Najbardziej przydatny kolejny pomiar to ślepa ocena przez graczy par scen ze zmianą tylko jednego szczegółu, z osobnym pytaniem o odczucie i decyzję.

## Osobowość i ślady doświadczeń

Na starcie dla 599 czynności włączam poprawki z [wcześniejszego modelu zainteresowań](warstwy_pola_pl.md). Wyjściowe nachylenia dotyczą 62 zainteresowań. Siła projekcji rośnie liniowo od 0 dla podobieństwa 0,35 do 1 dla 0,70. Przeniesienie na nowe czynności pozostaje hipotezą. Dla pozostałych bodźców wspólna baza jest identyczna. Nie przenoszę profilu gotowości do jedzenia owadów na wszystkie potrawy. Przy ujemnym śladzie działa wcześniejsza reguła szerokości z cechami wrażliwości na zagrożenie i poszukiwania nowości. W tym wariancie każdy bodziec jest jedną obserwacją.

Po jednym silnym urazie u Eddy zmiana dla szalika po bliźnie spadła z −0,165 do zera, gdy zwiększyłem udział definicji. Zmiana dla czerwonego wina po winie zmalała z −0,297 do −0,236. Dla szatni po płaszczu pozostała zmiana −0,132. To przykłady użyte podczas rozwijania metody. Nie dowodzą ogólnego wyeliminowania fałszywych skojarzeń.

## Integracja

```python
from engine.atlas import load_atlas
from engine.credit import on_contact
from engine.offers import consider
from engine.runtime import init_runtime
from engine.simulation import tick
from engine.yaml_io import load_persona

atlas = load_atlas("data/atlas")  # raz na świat
cfg = load_persona("data/personas/edda.yaml", "calibration/defaults.yaml")
npc = init_runtime(atlas.bind(cfg))
source, probe = atlas.key("tavern"), atlas.key("alehouse")
before = npc.affinity(probe)
offer = consider(npc, source)
if offer.accepted:
    npc = on_contact(npc, source)
    tick(npc, 0, offer.outcome(0, -1, impact=1))
print(before, npc.affinity(probe))
```

[Moduł atlasu](../engine/atlas.py) jest opcjonalny. Zajmuje wolne pole affinity w konfiguracji i zachowuje pierwszeństwo jawnych wyjątków. Przed przekazaniem skutku do tick trzeba przypisać wynik on_contact. Do zapisu stanu potrzebna jest też lista credit.landmarks obok affinity_values i affinity_pending. Wersja atlasowa zakłada jeden opis na bodziec i nie obsługuje dodatkowego affinity_observation z wariantu dwuwidokowego. Nowe opisy spoza katalogu wymagają kompilacji offline. Brak identyfikatora daje neutralny odczyt. Wersja instalowana jako sam pakiet engine potrzebuje ścieżki do katalogu danych.

Graf ma 68 892 nieskierowane połączenia przy progu kosinusa 0,45. Mediana to 18 sąsiadów, a 120 bodźców nie ma żadnego sąsiada. Te ostatnie dalej mają ocenę startową i mogą zbierać własne doświadczenia. Temperatura wynosi 0,045, środek przenoszenia 0,60. Tempo aktualizacji wynosi 0,30, czas połowicznego zaniku śladu 24 s, próg słabych impulsów 0,5 i czas połowicznego zaniku oczekujących sygnałów 12 s. Parametry czasu pochodzą z wcześniejszych eksperymentów. Stan chwilowy nadal obsługuje silnik.

Na tym PC dwa przebiegi dały około 0,26–0,32 s wczytywania. Pomiar rozmiaru współdzielonych obiektów Pythona przez rekurencyjne sys.getsizeof dał około 65 MiB. Przy 500 aktywnych kontaktach na jedną postać prosty odczyt kosztował średnio 2–3 µs, a pełny krok z jednym zdarzeniem około 0,86–1,14 ms. [Skrypt pomiarowy](../eval/atlas.py) obejmuje 1 000 odczytów i 100 kroków. Wyjaśnienie decyzji oraz aktualizacja pozostają zależne od długości historii kontaktów. To nie jest pomiar tłumu NPC.

## Odtworzenie danych

Do korzystania z artefaktów w data/atlas wystarcza standardowa instalacja projektu. Ponowny trening wymaga NumPy, sentence-transformers oraz lokalnej rewizji MiniLM wskazanej w [kompilatorze](../experiment/build_semantic.py). W katalogu build umieść poniższe trzy pliki. Ich sumy SHA-256 sprawdza skrypt.

- [wordnet.zip z NLTK Data](https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/corpora/wordnet.zip) zawiera Princeton WordNet 3.0. Wybrane definicje są skrócone. Obowiązuje [licencja WordNet](../data/atlas/WordNet-LICENSE.txt).
- [count_1w.txt Petera Norviga](https://norvig.com/ngrams/count_1w.txt) służy wyłącznie do porządkowania kandydatów według częstości.
- [Załącznik ESM 2 do Glasgow Norms](https://static-content.springer.com/esm/art%3A10.3758%2Fs13428-018-1099-3/MediaObjects/13428_2018_1099_MOESM2_ESM.csv) zapisz jako glasgow.csv.

Uruchom kolejno `python -m experiment.atlas_fit`, `python -m eval.atlas` i `python -m pytest -q tests/test_atlas.py`. Artefakty nie wymagają pobierania danych w trakcie gry.
