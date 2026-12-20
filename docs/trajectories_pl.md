# Co w doświadczeniu NPC zmienia kolejność zdarzeń?

W jednym z testów NPC wysyła sześć wiadomości gołębiem. W pierwszej historii
zaczyna od trzech sukcesów, po których przychodzą trzy porażki. W drugiej
wszystko dzieje się w odwrotnej kolejności. Siła poszczególnych doświadczeń,
momenty wysyłek i stan początkowy są takie same w obu próbach. Suma wyników
w obu wynosi zero.

W kroku 17 pytamy także o wysyłkę **krukiem**, której NPC nigdy nie próbował,
i o **pieczenie gołębia**. Drugi opis zawiera to samo słowo w innym kontekście.

| Zmiana oceny od początku | Po serii kończącej się porażkami | Po serii kończącej się sukcesami |
|---|---:|---:|
| Gołąb pocztowy, pole | −0,311 | +0,380 |
| Kruk pocztowy, pole | −0,119 | +0,145 |
| Kruk pocztowy, oczekiwanie z dziennika | −0,231 | +0,392 |
| Kruk pocztowy, pamięć pojedynczych obiektów | 0,000 | 0,000 |
| Pieczenie gołębia, pole | −0,006 | +0,006 |

To pierwsza para z odwróconą kolejnością w [teście](../data/trajectories/test.jsonl),
`test-00-curious-reversal-a` oraz `-b`. Pole odtwarza kierunek zmiany dla kruka.
Efekt jest słabszy od oczekiwania autora scenariusza.

## Co i jak kalibrujemy

Wspomnienia i obiekty mają angielskie opisy. Zamrożony MiniLM koduje je poza grą
w 384 wymiarach. Wszystkie obiekty danej części zbioru są w indeksie przed
pierwszym krokiem. Każdy NPC ma trzy wspomnienia z własnymi ocenami początkowymi.
Oceny zmieniają się w trakcie gry. Położenia wynikają z tekstu i pozostają stałe.

Uczenie offline dobiera parametry pola. Wagi MiniLM pozostają bez zmian.
Uczenie w grze aktualizuje pamięć konkretnego NPC po każdym wyniku.
Silnik otrzymuje identyfikator obiektu i skutek działania, np. −0,79.
Oczekiwana późniejsza ocena, typ scenariusza, temperament i role obiektów
pozostają po stronie eksperymentu.

[Autor syntetycznych ocen](../experiment/story_oracle.py) czyta wcześniejsze
zdarzenia z dziennika. Zależnie od temperamentu dłużej pamięta porażki
lub mocniej reaguje na sukces. Dwa wyraźne zgodne doświadczenia osłabiają
wcześniejsze sprzeczne przesłanki. Wpływ zapisu maleje skokowo wraz z wiekiem.
Generator korzysta z ręcznie przypisanych ról. Dla pokrewnej czynności zakłada
55% wpływu, dla innego kontekstu 5%, dla dalekiej kontroli zero.
**To założenia eksperymentu.** Pole musi samo wywnioskować pokrewieństwo z opisów.
Generator nie zna wektorów ani przewidywań silnika.

## Podział danych

| Część | Tematy | Historie | Przeznaczenie |
|---|---:|---:|---|
| [Trening](../data/trajectories/train.jsonl) | 16 | 256 | Dopasowanie tempa aktualizacji i czasu zaniku |
| [Walidacja](../data/trajectories/validation.jsonl) | 6 | 96 | Wybór sposobu ważenia podobieństw |
| [Test](../data/trajectories/test.jsonl) | 8 | 128 | Ocena zamrożonej konfiguracji |
| [Sceny fabularne](../data/trajectories/challenge.yaml) | 10 | 10 | Osobne porównania jakościowe |

Każdy z 30 [tematów](../data/trajectories/scenes.yaml) ma dwa temperamenty,
cztery układy doświadczeń i po dwie wersje historii. Po podziale tematy,
identyfikatory, opisy i pełne sekwencje wyników są rozłączne. Wspólny jest
mechanizm tworzenia historii. Jeden układ znaków w każdym zbiorze jest unikalny.
W teście to naprzemienne sukcesy i porażki.

W każdym przebiegu zapisujemy stan wyjściowy, sześć pomiarów po kolejnych
zdarzeniach i dwa po przerwach trwających łącznie 8 i 24 kroki od ostatniego
zdarzenia. Odczyt w chwili t uwzględnia wyłącznie wyniki z chwil wcześniejszych.
Daje to 17 280 ocen czterech obiektów, z czego 15 360 po rozpoczęciu historii.
Wielokrotne pomiary tych samych historii są zależne.

Na treningu sprawdzamy 99 par tempa uczenia i czasu zaniku dla każdego z 12
ustawień jądra podobieństwa. Każdy model pamięci ma własne dopasowanie.
Walidacja wybiera jądro według błędu pola. Wszystkie porównywane metody startują
z identycznych przewidywanych ocen obiektów. Zestaw danych i [protokół](../data/trajectories/README.md)
zapisano w Git przed dopasowaniem, a [konfigurację](../experiment/trajectory_fit.json)
przed pierwszym obliczeniem wyników testu.

## Wynik

Miarą jest średni błąd bezwzględny **zmiany** oceny względem początku historii.
Ocenę mierzymy w skali od −1 do +1. Mniej znaczy lepiej. Każdy z czterech
obiektów i ośmiu późniejszych odczytów waży tyle samo.

| Model | Walidacja | Test | Obiekt użyty | Pokrewny | Inny kontekst | Daleki |
|---|---:|---:|---:|---:|---:|---:|
| Pole | 0,0722 | **0,0751** | 0,1802 | **0,1037** | 0,0165 | 0,00005 |
| Pamięć pojedynczych obiektów | 0,0926 | 0,0944 | **0,1450** | 0,2134 | 0,0192 | 0 |
| Wspólna aktualizacja wszystkich obiektów | 0,1488 | 0,1491 | 0,3521 | 0,1774 | 0,0259 | 0,04087 |
| Stan początkowy przez całą grę | 0,1559 | 0,1553 | 0,3887 | 0,2134 | 0,0192 | 0 |

Pole daje o 20,4% niższy błąd ogółem niż pamięć pojedynczych obiektów.
Ta przewaga występuje we wszystkich ośmiu tematach testowych. Najwięcej
zyskujemy przy przenoszeniu doświadczenia. Dla użytego obiektu pamięć indywidualna
jest dokładniejsza. Po 24 krokach przerwy najniższy błąd ma wariant statyczny,
bo w syntetycznych dziennikach ślad doświadczenia prawie zanika.

Wszystkie trzy metody z pamięcią poprawnie porządkują 16 z 16 par po odwróceniu
zdarzeń. Statyczny odczyt daje 16 remisów. Sama wrażliwość na kolejność
nie wyjaśnia przewagi pola. Decyduje głównie reakcja na nowy, pokrewny obiekt.

Dodatkowe 10 scen napisała AI bez dostępu do wyników, reguł dziennika i ocen
modelu. Występują w nich również zdarzenia dotyczące różnych obiektów.
Sprawdzamy wzrost, spadek lub zmianę nieprzekraczającą 0,05. Pole odtworzyło
29 z 29 oczekiwań, pamięć pojedynczych obiektów 19 z 29. Różnicę stanowi
10 prób przeniesienia na nieużywany obiekt. Sceny sprawdzają kierunek i próg,
więc znaczny błąd siły reakcji może pozostać niezauważony.

[Pełny raport](../eval/trajectory_results.json) zawiera też błędy
bezwzględnych ocen, wyniki według tematu i temperamentu oraz każdy sprawdzony
przypadek fabularny. Test odtwarza pole funkcją `simulation.tick`.
Na tych samych wejściach sprawdza zgodność z obliczeniami treningowymi
z tolerancją 1e-12.

## Osobny odczyt dla obiektów bez własnej historii

Po pierwszym teście dodałem do [raportu](../eval/trajectory_results.json)
sekcję `transfer`. Wykorzystuje ten sam podział i zamrożone parametry.
To dodatkowa analiza znanego wyniku. Nie użyłem jej do ponownego strojenia.

Każdy z ośmiu pokrewnych obiektów ma opis w indeksie. Żaden nie występuje jako
własne wspomnienie ani nie otrzymuje bezpośrednio skutku zdarzenia w całym
zbiorze testowym. Przykładowo NPC ma wspomnienie wysłania gołębia, a my pytamy
o kruka. W 128 historiach daje to 1024 odczyty po rozpoczęciu rozgrywki.

- W 835 odczytach dziennik przewidywał zmianę większą niż 0,05 co do modułu.
  Pole przewidziało właściwy kierunek i przekroczyło ten sam próg w **719 z 835**
  odczytów (86,1%). Wspólna aktualizacja wszystkich obiektów osiągnęła 340 z 835.
  Pamięć przypisana do konkretnego obiektu pozostawiła ocenę bez zmian.
- W 833 z 835 odczytów ocena pokrewnej czynności przesunęła się silniej niż ocena
  czynności o podobnym słownictwie, lecz w innym kontekście. Ten drugi obiekt
  oraz daleka kontrola miały jednak własne blisko dopasowane wspomnienia.
  To ułatwia zachowanie stabilności ich ocen.

Te odczyty mierzą przenoszenie doświadczeń. Osobną kwestię pomyłki przy
sprzecznych skojarzeniach pokazuje [Podejrzany kielich](affinity_pl.md#podejrzany-kielich).

## Uruchomienie

Z katalogu projektu uruchom [Affinity-Calibrated.cmd](../Affinity-Calibrated.cmd)
lub `python -m eval.affinity_demo --calibrated --open`. Wystarczy Python 3.11+
i PyYAML. W karczmie obowiązuje tempo 0,30, czas połowicznego zaniku 24 sekundy
symulacji, `tau=0.035` i `w0≈4.94e-10`. Po dwóch kiepskich porcjach gulaszu
ocena niepróbowanej zupy spada z +0,2297 do −0,3709. Przykład dotyczy
preferencji obiektów. Relacje między ludźmi wymagają osobnych danych.

Poniższe polecenia odtwarzają kolejne etapy. Do dopasowania i oceny potrzeba
również NumPy. Ostatnie trzy polecenia zapisują odpowiednio historie z manifestem,
dopasowanie i raport. Po edycji danych zachowaj poprzednią wersję eksperymentu.

```powershell
python -m eval.affinity_demo --calibrated --report
python -m experiment.trajectories
python -m experiment.fit_trajectories
python -m eval.trajectory_benchmark
```

Odtworzenie samych testów z dołączonych plików nie wymaga pobierania modelu.
Po zmianie opisów przebuduj indeksy przez `python -m experiment.trajectories --embed`
z [lokalną kopią MiniLM](affinity_build.md).

## Co pozostaje do sprawdzenia

Zbiory pokazują, czy silnik potrafi odtworzyć konkretne założenia o pamięci.
Książkowy opis pojedynczej sceny może dostarczyć treści wspomnienia, ale sam
nie wystarcza do ustalenia tempa uczenia lub zapominania. W tej próbie nie ma
ocen graczy. Po obejrzeniu wyników te same przypadki służą do kontroli regresji.

Do dalszej walidacji warto odłożyć nowe tematy i zebrać od ludzi oceny tego
samego NPC przed zdarzeniami, po nich i po przerwie. Oceniający powinni widzieć
tylko dotychczasową historię bez prognozy modelu. Szczególnie przydatne będą
sytuacje, w których język jest podobny, a znaczenie dla postaci się różni,
oraz takie, w których jedna rzecz stanowi wyjątek od ogólnego upodobania.
