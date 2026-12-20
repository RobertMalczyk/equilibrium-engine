# Jak uczyć Affinity Field na wyborach postaci

**Największą różnicę w tym pilotażu dało opisanie tego, co postać ma zrobić i co może zyskać lub stracić.** Na 24 nowych scenach model z cechami trafił 31 z 48 wyborów dwóch pominiętych postaci. Z opisami fabularnymi trafił 23. Wspólne pole po zmianie opisów trafiło 30 razy. Przewaga samej personalizacji to jeden trafiony wybór.

To test mechanizmu na syntetycznych decyzjach siedmiu fikcyjnych NPC. Oceny przygotowała AI na podstawie opisów postaci i ich cech. Wcześniejszy [eksperyment z dziennikami](dzienniki_pl.md) nie dostarczył profili psychologicznych ani pełnych zestawów dostępnych działań. Nie używaliśmy go jako źródła odpowiedzi w tej próbie.

## Co dokładnie podlega uczeniu

Postać może wybrać miesiąc pracy przy bramie z wyżywieniem albo jedną lepiej płatną dniówkę bez posiłków. Zapisujemy obie dostępne możliwości, cechy postaci i wybór. Wybór dniówki nie świadczy jeszcze o tym, że stała praca byłaby przykrym doświadczeniem.

W scenie 18 dodatkowego testu wspólne pole faworyzowało dniówkę. Po uwzględnieniu osobowości Branic wybrał dniówkę, Halgrim stałą pracę. Obie prognozy zgadzają się z zapisanymi odpowiedziami. W scenie 7 model pomylił się dla obu postaci. Branic wolał poczekać z powtórzeniem plotki, Halgrim ją przekazał. W danych wzorcowych jest odwrotnie.

Dla każdego wyboru stosujemy trzy kroki.

1. **Wspólne pole.** Zamrożony MiniLM koduje opisy w 384 wymiarach. Każda z 96 możliwości treningowych wyznacza miejsce w przestrzeni. Dla dowolnego działania silnik liczy udział każdego z tych miejsc na podstawie podobieństwa opisu. Uczymy wartości w tych miejscach z różnic między wybieranymi i pomijanymi działaniami.
2. **Osobowość.** Dla tego samego wyboru mierzymy, jak głos postaci odbiega od średniej jej grupy. Druga regresja uczy zależności tej różnicy od dziesięciu istniejących cech NPC. Każde miejsce w polu ma własny zestaw współczynników. To zastępuje eksperymentalną ręczną regułę, która wzmacniała każde ujemne skojarzenie wraz z wrażliwością na zagrożenie.
3. **Doświadczenie.** Przy tworzeniu NPC łączymy wspólną wartość i poprawkę wynikającą z cech. Ta wartość staje się punktem, do którego pole wraca przy wygasaniu pamięci. Podczas gry standardowy `tick()` aktualizuje pamięć tylko na podstawie doświadczonych skutków. Samo odrzucenie oferty nie uczy, że była szkodliwa.

Nazwy współrzędnych nie oznaczają cech charakteru. Identyfikatory umożliwiają odnalezienie opisów w indeksie. Model nie korzysta z numeru sceny, imienia postaci, tematu czy zapisanego wyniku jako cechy wejściowej. Współrzędne są gotowe przed grą. Postacie różnią się wartościami pola. Nowy opis wymaga przygotowania wektora tym samym enkoderem.

## Wyniki na niewidzianych scenach

Dane powstały w osobnych sesjach AI. Każda z siedmiu postaci otrzymała te same pary. W treningu uczestniczyli Lutek, Edda, Wojsław, Cichy i Welf. Branic i Halgrim byli poza uczeniem i doborem parametrów. Przy prognozie użyliśmy tylko ich istniejących cech. Ich wybory z części treningowej i walidacyjnej pozostały niewykorzystane.

| Część | Pary | Wykorzystane wybory |
| --- | ---: | ---: |
| Trening, 8 tematów | 48 | 240 |
| Walidacja, 4 inne tematy | 16 | 80 |
| Pierwszy test, 4 kolejne tematy | 20 | 40 nowych profili + 100 znanych |
| Dodatkowy test, 4 nowe tematy | 24 | 48 nowych profili + 120 znanych |

**W pierwszym teście personalizacja zawiodła.** Przy oryginalnym brzmieniu scen wspólne pole trafiło 23/40, po uwzględnieniu cech 20/40, a po zamianie profili 22/40. Błąd Briera wzrósł z 0,2496 do 0,2545. Dobór parametrów zamrożono przed testem.

Po tym wyniku powstał drugi sposób opisywania akcji. Przykładowo zamiast szczegółów o bramie i ekipie budowlanej zostawiliśmy fakt, że postać ma dołączyć do zespołu na dłużej z zapewnionymi posiłkami. Osoby przygotowujące parafrazy w osobnych sesjach AI widziały obie opcje, bez głosów, nazw postaci, cech i wyników. Oryginał oraz parafraza używają tego samego enkodera. Dla obu reprezentacji osobno wybrano parametry z tej samej siatki na walidacji.

**Nowy test** zawiera wskazywanie drogi, wiadomości i sekrety, prace budowlane oraz świąteczne relikwie. Oba warianty otrzymały identyczne pary wyborów. Mniejszy błąd Briera oznacza lepszą zgodność z głosami przy przyjętej skali poparcia. Stały wynik 0,5 daje błąd 0,25.

| Metoda dla Branica i Halgrima | Trafienia / 48 | Brier |
| --- | ---: | ---: |
| Oryginał, wspólne pole | 20 | 0,2514 |
| Oryginał, pole z cechami | 23 | 0,2545 |
| Opis działania, głos najbliższej pary treningowej | 28 | 0,3250 |
| Opis działania, wspólne pole | 30 | 0,2364 |
| Opis działania, pole z cechami | **31** | **0,2318** |
| Opis działania, zamienione profile | 23 | 0,2482 |

W 12 z 24 par wzorcowe decyzje obu postaci różniły się. Pole z cechami wybrało wtedy przeciwne opcje sześć razy i **pięć razy poprawnie przypisało obie decyzje**. Gdy była to po prostu różnica w sile poparcia dla A, poprawny porządek wystąpił w 9 z 12 scen. To pokazuje, ile rozróżnienia traci się przy rozstrzyganiu samego znaku.

| Obszar | Wspólne pole | Z cechami |
| --- | ---: | ---: |
| Wskazywanie drogi | 9/12 | 8/12 |
| Wiadomości i sekrety | 9/12 | 7/12 |
| Budowa | 7/12 | 9/12 |
| Święto i relikwie | 5/12 | 7/12 |

**Wynik nie utrzymuje się dla wszystkich postaci.** Na 120 wyborach pięciu znanych profili z nowych scen opis działania z cechami dał 67 trafień i błąd 0,2584. Dla oryginalnego tekstu z cechami było 65 trafień i błąd 0,2494. Po zmianie reprezentacji model bywał bardziej przekonany do błędnej odpowiedzi.

### Jak wrażliwy jest wynik?

Po teście sprawdziliśmy wrażliwość na zestaw scen. Dla nowych postaci zmiana opisu przy modelu z cechami obniżyła błąd w 16 z 24 scen. Przewaga pozostała po pominięciu dowolnego jednego tematu. Dodanie cech do ogólnych opisów pomogło w 12 scenach i zaszkodziło w 12. Po pominięciu relikwii średnia przewaga cech znika.

W 10 000 powtórzeń losowaliśmy ze zwracaniem po sześć scen z każdego tematu, zachowując obie postacie w parze. Środkowe 95% zmian błędu na korzyść opisu działania mieściło się od 0,0026 do 0,0437. Dla samej personalizacji zakres wynosił od −0,0095 do 0,0193. To diagnostyka tych 24 scen. Nie uwzględnia niepewności co do innych autorów, postaci i tematów. Ten sam typ AI przygotował głosy na podstawie profili, których cechy są wejściem modelu. Pięć profili nie pozwala określić niezależnego wpływu dziesięciu cech.

## Wino i uczenie w czasie gry

W dodatkowym odtworzeniu Branic porównuje nowe wino o zapachu żywicy i skórki pomarańczy ze zwykłym winem od tego samego kupca. Druga para dotyczy picia grzanego wina ze wspólnej misy albo czekania na osobny kubek. Postać nigdy nie wypróbowuje tej drugiej pary. Wartości pochodzą z wariantu z opisami działań.

| Stan pamięci Branica | Nowe wino | Zwykłe | Wspólna misa | Osobny kubek |
| --- | ---: | ---: | ---: | ---: |
| Przed wyborem | +0,0929 | −0,0737 | +0,2010 | −0,0407 |
| Po złym skutku | −0,1709 | −0,0753 | +0,1979 | −0,0426 |
| Po dobrym skutku | +0,3100 | −0,0720 | +0,2027 | −0,0387 |
| Bez informacji o skutku | +0,0929 | −0,0737 | +0,2010 | −0,0407 |

Trzy odrębne przebiegi zaczynają się w tym samym miejscu. Po złym skutku Branic przy kolejnym takim wyborze preferuje zwykłe wino. Ocena osobnego kubka zmieniła się nieznacznie. Wariant ogólny traci informację o tym, że oba zdarzenia dotyczą wina. Trzeba to uwzględnić, gdy istotne są zapach, konkretny przedmiot albo osoba. Test dotyczy wyboru między dostępnymi opcjami. Nie mierzy bezwzględnej chęci wypicia czegokolwiek.

## Definicja modelu

Dla pary działań A i B obliczamy różnicę udziałów wspomnień `D = shares(A) − shares(B)`. Głos `y` to +1 dla A i −1 dla B. `m` oznacza średni głos w scenie. `z` jest wektorem cech NPC po odjęciu średniej profili treningowych.

- Pierwsza regresja grzbietowa dopasowuje `D · b` do `m`.
- Druga dopasowuje `D · W · z` do `y − m`. Wykorzystuje iloczyn cech sytuacji i postaci, więc jedna cecha może inaczej wpływać na różne miejsca pola.
- Początkowa wartość każdego miejsca w pamięci to `clip(b + W · z, −1, 1)`. Przed pierwszym krokiem wystarcza jednorazowe mnożenie dla każdego NPC.
- O wyborze decyduje znak różnicy `d = affinity(A) − affinity(B)`. Do oceny błędu przyjęto `p(A) = (1 + clip(d, −1, 1)) / 2`. To umowna skala, bez kalibracji prawdopodobieństwa. W teście nie było remisów pola.

Wariant z parafrazami wybrał temperaturę 0,035, karę 0,01 dla pola i 1 dla osobowości. Dla oryginału było to 0,07, 0,1 i 0,01. Zmiana wyniku dotyczy reprezentacji wraz z jej dopasowaniem. Tempo aktualizacji 0,3 i okres półtrwania 24 w jednostkach czasu silnika pochodzą z [poprzednich prób czasowych](trajectories_pl.md). Nie wyprowadzamy ich z samych wyborów.

## Uruchomienie

Z katalogu repozytorium z Pythonem 3.11+ i PyYAML można odtworzyć oceny bez sieci. Dopasowanie, analiza wrażliwości i testy wymagają NumPy. Testy wymagają też pytest.

```powershell
python -m experiment.preference_data
python -m experiment.preference_data --views
python -m experiment.fit_preferences
python -m experiment.fit_preferences --views
python -m eval.preference_pilot
python -m eval.preference_pilot --transfer
python -m eval.preference_live
python -m eval.preference_sensitivity
python -m pytest -q --runslow tests/test_preference_learning.py
```

Pierwsze dwa polecenia sprawdzają kompletność indeksów. Opcjonalne `--embed` odbudowuje je z lokalnego MiniLM. Opisy działań są gotowymi danymi. Automatyczna parafraza w trakcie gry nie jest potrzebna. Zamrożone dopasowania są w repozytorium, więc do samego odtworzenia można pominąć oba polecenia `fit_preferences`.

### Podłączenie do gry

```python
import json
from pathlib import Path
from engine.preference import learned_overlay
from engine.runtime import init_runtime
from engine.semantic import load_index
from engine.yaml_io import load_persona

data = Path("data/preference_pairs")
bank = load_index(data / "train.views.minilm.json")
world = load_index(data / "transfer.views.minilm.json")
model = json.loads(Path("experiment/preference_views_fit.json").read_text(encoding="utf-8"))
files = ("data/personas/branic.yaml", "calibration/defaults.yaml")
profile = load_persona(*files)
overrides = learned_overlay(bank, world, model["personal"], profile.traits)
rt = init_runtime(load_persona(*files, param_overrides=overrides))
a, b = list(world.catalog["objects"])[:2]
print(rt.affinity(a), rt.affinity(b))
```

Moduł przygotowuje opcjonalną konfigurację pola dla obiektów. Ustawia jeden zestaw skojarzeń początkowych. Ręczne oceny `affinities` nadal wygrywają z polem. Nie podłączamy jednocześnie dwóch konfiguracji pola obiektów. Stan chwilowy, relacje, selektor akcji i pętla symulacji pozostają w silniku. Sam test izoluje skłonność do działania od bieżącego nastroju. Nie zmieniliśmy domyślnych postaci ani reguł gry.

### Własne dane

[Procedura dopasowania](../experiment/fit_preferences.py) udostępnia `fit_fields(training, validation, profiles, learning)`. Dwie pierwsze wartości to trójki z indeksem, listą par identyfikatorów i macierzą głosów ±1. Trening używa indeksu `memories`, walidacja osobnego zbioru działań. Kolumny głosów odpowiadają kolejności wpisów słownika profili. Funkcja wymaga ocen każdego profilu dla każdej pary. Dane niepełne wymagają osobnej obsługi braków. Brak wyboru nie jest głosem przeciwko danej opcji.

Przy zbieraniu danych z gry warto przed wyborem zapisać obie możliwe akcje, dostępny opis, profil i chwilowy stan NPC. Oddzielny wpis powinien zawierać późniejszy efekt faktycznie wybranej akcji. Zanim potraktujemy wynik jako model ludzi, potrzebny jest kolejny test na niezależnych wyborach graczy lub scenarzystów. Dla łączenia przedmiotów z sytuacją warto porównać opis działania z opisem zawierającym również bodźce zmysłowe, utrzymując resztę procedury bez zmian.

[Protokół](../data/preference_pairs/README.md) · [Integracja](../engine/preference.py) · [Pierwszy test](../eval/preference_results.json) · [Drugi test, oryginał](../eval/preference_transfer_original.json) · [Drugi test, opis działania](../eval/preference_transfer_views.json)
