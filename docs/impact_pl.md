# Impact i powtarzanie doświadczeń

Pojedynczy nieprzyjemny łyk wina może pozostawić słaby ślad. Jeśli podobna sytuacja szybko się powtórzy, ślady mogą razem zmienić preferencję. Silne doświadczenie zmienia ją już w chwili zapisu skutku. Nowa wartość jest widoczna po zakończeniu bieżącego kroku silnika.

## Próba na wyuczonym polu

Uruchom `python -m eval.impact_demo --html` w katalogu projektu i otwórz `build/Impact.html`. Wystarczy Python 3.11+ i PyYAML. Wersja tekstowa jest dostępna przez `python -m eval.impact_demo`. Podgląd zawiera wyniki rzeczywistych wywołań `tick()` dla Branica i Halgrima, dwóch kierunków skutku, 11 poziomów siły, czterech odstępów i maksymalnie 12 powtórzeń.

Użyliśmy [wyuczonego pola łączącego percepcję i działanie](dwa_opisy_pl.md). Branic zaczyna od oceny wina +0,435. Wszystkie trzy serie mają tę samą sumę sił przykrych doświadczeń, równą 0,8. Mierzymy ocenę bezpośrednio po ostatnim zdarzeniu. Każda seria zaczyna się od nowej kopii postaci.

| Historia | Pierwszy zapis | Wino | Podobne, niepróbowane wino |
| --- | --- | ---: | ---: |
| Przed próbą | Brak | +0,435 | +0,305 |
| Jeden impuls 0,8 | Od razu | +0,138 | +0,084 |
| Cztery razy 0,2 co 3 s | Czwarta próba | +0,202 | +0,133 |
| Cztery razy 0,2 co 30 s | Brak | +0,435 | +0,305 |

Przy częstej serii najsilniejsze skojarzenie gromadziło kolejno −0,183, −0,337 i −0,466. Przy czwartym zdarzeniu osiągnęło około −0,575. Silnik wysłał impuls do tego miejsca w polu i wyzerował jego ślad. Przy dłuższych odstępach po czwartym zdarzeniu ślad wynosił −0,222. Nie zmienił oceny.

Dodatkowo w teście gospody trzy drobne ujemne doświadczenia z gulaszem, zupą i ponownie gulaszem razem zmieniły ocenę zupy na ujemną. Zastąpienie środkowej potrawy chlebem nie wywołało takiej zmiany. Zachodzi to dlatego, że oba grzybowe dania pobudzają w dużej mierze te same skojarzenia.

To kontrolowane ekspozycje, bez sprawdzania, czy postać zgodziłaby się na każdą kolejną próbę. W grze skutek należy przekazywać wyłącznie po wydarzeniu, które rzeczywiście nastąpiło. Progi i czasy dobrano do demonstracji. Nie są wyuczone z danych o ludziach.

## Konfiguracja

Do istniejącego `affinity_field.learning` dopisz sekcję `impact` z [pliku demonstracyjnego](../data/affinity/impact.yaml). Przykładowy kompletny fragment ustawień uczenia wygląda tak.

```yaml
learning:
  rate: 0.30
  half_life: 24
  impact:
    threshold: 0.50
    half_life: 12
```

- `rate` ogranicza część każdej wartości pola, którą można zastąpić w jednym kroku.
- `learning.half_life` opisuje powrót zmienionej preferencji do indywidualnej wartości początkowej.
- `impact.half_life` dotyczy tylko śladu oczekującego na zapis. Po tym czasie pozostaje jego połowa.
- `impact.threshold` należy do przedziału (0, 1]. Określa próg natychmiastowego impulsu oraz zapisu nagromadzonego śladu.

Oba czasy korzystają z tej samej skali czasu co pozostałe mechanizmy silnika. W demonstracji krok ma 3 sekundy. Przerwa wymaga wywołania pustych kroków. Samo zwiększenie etykiety `t` nie przesuwa pamięci.

Bez sekcji `impact` działa dotychczasowe uczenie ciągłe. Ustawienia są opcjonalne dla pola obiektów i czynności. Nie zmieniają osobnego pola relacji z ludźmi ani mechanizmu emocji.

## Jak przesłać skutek

```python
from engine.offers import consider
from engine.runtime import init_runtime
from engine.simulation import tick
from eval.impact_demo import config

rt = init_runtime(config("branic"))
offer = consider(rt, "cellar-source")
if offer.accepted:
    result = offer.outcome(0, -1, impact=0.2)
    trace = tick(rt, 0, result)
    print(rt.affinity("cellar-source"))
    print(trace.to_dict()["affinity"]["impact"]["released"])
```

Dla zwykłego `RawEvent` przekaż `context={"affinity_experience": -1, "affinity_impact": 0.2}`. Możesz też użyć skutku przypisanego do typu zdarzenia w `learning.outcomes`. Obliczenie to `sygnał = skutek × intensity × affinity_impact`. Skutek ma zakres od −1 do +1, pozostałe mnożniki od 0 do 1. Domyślna siła wpływu wynosi 1. Podaj znak jako ±1, jeśli cała wielkość ma pochodzić z parametru `impact`. Przekazanie −0,2 i 0,2 naraz daje −0,04 przy pełnej intensywności.

Wpływ dotyczy tylko uczenia pola. Zmiana `intensity` może również zmieniać inne reakcje silnika. Samo wykonanie czynności bez informacji o skutku nie tworzy preferencji. Przedmioty ocenione bezpośrednio w `affinities` oraz przedmioty spoza indeksu pomijają uczenie.

## Kiedy powtórzenia wystarczą?

Każde miejsce w pamięci NPC przechowuje dodatkowy ślad, który może być dodatni lub ujemny. Na początku aktualizacji ślad słabnie. Następnie silnik dodaje do niego słabe sygnały pomnożone przez wagi podobieństwa. Przeciwne znaki się kompensują. Wszystkie zdarzenia z jednego kroku są liczone razem. Po osiągnięciu progu silnik ogranicza lokalny impuls do zakresu od −1 do +1, stosuje go raz i zeruje ślad tego miejsca.

Silny sygnał samodzielnie osiągający próg pomija oczekiwanie. Rozchodzi się po polu z dotychczasowymi wagami. Nie zasila śladu po raz drugi. Wcześniejsze słabe ślady nadal wygasają niezależnie. Jeżeli w tym samym kroku dochodzi do obu typów zapisu, dotychczasowy limit `rate` nadal obowiązuje. Podczas czekania na zapis wcześniej zmienione preferencje mogą naturalnie wracać do swojej wartości początkowej.

Graniczną wielkość śladu przed pierwszym zapisem można obliczyć dla regularnej serii słabych sygnałów o stałym znaku i sile `s`. We wzorze `w` oznacza wagę skojarzenia, `T` odstęp między zdarzeniami, a `H` okres półtrwania.

```text
w × |s| / (1 − 2^(−T/H))
```

Jeśli granica jest poniżej progu, nawet długa seria nie zapisze preferencji. W przykładzie wina przy wadze około 0,915 i sile 0,2 granica dla odstępu 30 sekund wynosi około 0,222, dla 3 sekund około 1,150. Pozwala to dobrać czas i próg do rytmu czynności w grze. Przy silnie rozproszonym podobieństwie drobne zdarzenia mogą nigdy nie zebrać wystarczającej siły w żadnym miejscu.

## Zapis stanu i diagnostyka

Do wznowienia uczenia w połowie serii potrzebne są obie mapy bez zaokrąglania. Przekaż je jako `init_runtime(cfg, {"affinity_values": rt.affinity_values, "affinity_pending": rt.affinity_pending})`. To przenosi pamięć pola. Pozostałe elementy stanu gry zapisuje się niezależnie. Brak danych o śladzie w starym zapisie oznacza start od zera.

Ścieżka `trace.to_dict()["affinity"]["impact"]` podaje ślady przed i po kroku, próg, współczynnik zaniku, indeksy bezpośrednich impulsów oraz skojarzenia, które właśnie osiągnęły próg. Dane diagnostyczne są zaokrąglone. Do wznowienia gry używaj stanu postaci.

[Mechanizm](../engine/affinity_field.py) · [Próba](../eval/impact_demo.py) · [Testy](../tests/test_impact_runtime.py) · [Opis techniczny](live_affinity.md)
