# Jak osobowość i doświadczenie zmieniają pole

**Wynik.** Udało się zachować trzy rozdzielne składniki oceny oferty. Na starcie działa wspólna preferencja z danych, następnie poprawka wyliczona z cech NPC. Podczas gry dochodzi ślad doświadczenia. W próbie z 97 ofertami i siedmioma postaciami sama poprawka zmieniła 75 z 679 decyzji. Po siedmiu wymuszonych doświadczeniach zmieniły się dalsze 34 decyzje względem startu z osobowością. Przy swobodnej odmowie i progu 0 zmieniła się tylko jedna. Tych liczb nie należy dodawać, ponieważ opisują kolejne porównania.

[Protokół sprzed uczenia](../data/layers/README.md) · [Dopasowanie](../data/layers/fit.json) · [Przebiegi silnika](../data/layers/play.json) · [Kod silnika](../engine/disposition.py) · [Wcześniejszy model](pole_poczatkowe_pl.md)

## Jedna lekcja, różne wnioski

W pierwszym przykładzie w podglądzie wszyscy doznają szkody po zjedzeniu pierożków ze świerszczami. Sprawdzamy następnie chęć zjedzenia **innej, taniej porcji owadów**. Nikt tej drugiej porcji nie próbował. Wartość odmowy wynosi zero.

| Postać | Wspólna ocena | Po uwzględnieniu cech | Po szkodzie | Wybór po szkodzie |
|---|---:|---:|---:|---|
| Lutek | +0,066 | +0,150 | +0,077 | Przyjmie |
| Branic | +0,066 | +0,009 | −0,065 | Odmówi |
| Halgrim | +0,066 | −0,330 | −0,404 | Odmówi |

Lutek i Branic początkowo chcieli spróbować. Spadek o około 0,073 wystarczył, żeby Branic zmienił zdanie. Halgrim odmawiał już wcześniej. Bez zmiany szerokości odczytu różnice między postaciami wynikają z ich punktów startowych. Kod porównuje wartości i oczekujące ślady wszystkich postaci po każdym wymuszonym skutku. Nie ma losowania ani wyjątków odwołujących się do imion.

To próba kontrolowana. Przy rzeczywistym prawie odmowy nikt z siedmiu NPC nie chciał pierwszych pierożków przy progu zero. W scenariuszu swobodnym to **Lutek** jako jedyny zjadł później pieczone larwy i otrzymał pozytywny skutek. Jego ocena niepróbowanej zupy podawanej przez przyjaciół wzrosła z −0,012 do +0,052. Gdy odmowa miała wartość −0,10, Lutek skusił się wcześniej na pierożki, doznał szkody i pod koniec odmówił ich ponownego zjedzenia.

## O ile wzrosła próba

Do wcześniejszych 66 414 ocen doszło 20 955 odpowiedzi o potrawach i 3501 pozycji rankingowych napojów. To razem 90 870 wartości w czterech zbiorach. Ranking dziewięciu produktów jest jednym powiązanym porządkiem. Dane nie są 90 870 niezależnymi obserwacjami. Różnych badań nie łączymy w fikcyjne biografie. Do symulacji wchodzą tylko źródła, dla których potrafimy określić sens każdej oferty.

| Dane | Osoby w treningu / walidacji / teście | Zastosowanie |
|---|---:|---|
| [Miroslav Sabo, Young People Survey](https://www.kaggle.com/datasets/miroslavsabo/young-people-survey) | 707 / 151 / 152 | Wcześniejsze 62 zainteresowania, dodatkowe wskaźniki cech z osobnych pytań |
| [Piekarska i in., Insects on the Menu, v1](https://doi.org/10.17632/4mdvfhrwrn.1) | 1333 / 286 / 286 | Gotowość do jedzenia owadów w 11 sytuacjach, dwie odrębne odpowiedzi o nowości i obawach |
| [Zanchini i in., ranking wariantów napoju, v2](https://doi.org/10.17632/z9pgh5h3py.2) | 272 / 58 / 59 | Dodatkowy test cech i preferencji na 9 rangach, bez wprowadzania kodów produktów do świata gry |
| [Xu, Tieland i Liem, v1](https://doi.org/10.17632/t62phbt8gf.1) | 109 / 24 / 24 | Poprzedni model zwykłych potraw, bez nowej poprawki osobowości |

Oba nowe zbiory udostępniono na [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Autorzy zbioru polskiego to Magda Piekarska, Anna Wojtkiewicz, Anna Zielińska, Alicja Kucharska, Jakub Gąsior, Damian Parol i Daniel Śliż. Autorzy zbioru napojów to Raffaele Zanchini, Peter Šedík, Jakub Bercik, Daniela Spina, Pavel Michálek i Giuseppe Divita. W projekcie przeskalowano odpowiedzi, opracowano krótkie opisy i zapisano parametry modeli oraz zagregowane wyniki. Surowe archiwa są poza repozytorium.

## Czego model uczy się z ankiet

W obu nowych zbiorach `novelty_seeking` reprezentuje deklarowaną chęć próbowania nowego jedzenia, a `threat_sensitivity` obawę przed takim jedzeniem. Nie są to bezpośrednie pomiary ogólnej osobowości. Dla zainteresowań pięć przybliżeń opisuje [protokół](../data/layers/README.md). Cierpliwość ma bezpośrednie pytanie. Przykładowo adaptacja do nowego miejsca jest słabszym odpowiednikiem ciekawości. Nie wykorzystujemy płci, wieku ani innych danych demograficznych.

Dla każdej oferty uczymy współczynniki regresji grzbietowej. Model ma postać

```text
początek = ogranicz(średnia oferty + wagi oferty · (cechy NPC − średnie cech), −1, 1)
ocena w grze = ogranicz(początek + suma wpływów doświadczeń, −1, 1)
```

Dane i podział zainteresowań są zgodne z wcześniejszym uczeniem macierzy preferencji. Program sprawdza zgodność średnich. Cechy pomagają także wtedy, gdy podajemy znane preferencje tej osoby. Przy pięciu podpowiedziach RMSE spadł z 0,602 do 0,599, przy dwunastu z 0,576 do 0,575. Korzyść ponad wcześniejszy model jest mała.

Poniższe wyniki dotyczą odłożonych ludzi bez żadnej podpowiedzi o ich ulubionych rzeczach. Dla ogólnej poprawki każda oferta tej samej osoby dostaje jednakowe przesunięcie. Dla modelu z osobnymi wagami każda ma własną poprawkę. Niższe RMSE jest lepsze. Kolejność oznacza odsetek poprawnie uporządkowanych par ofert tej samej osoby po pominięciu jej remisów. Remis modelu liczy się za pół punktu.

| Zadanie | Średnia RMSE | Ogólna poprawka | Osobne wagi | Po przetasowaniu cech | Kolejność, średnia → osobne wagi |
|---|---:|---:|---:|---:|---:|
| Potrawy z owadami | 0,8170 | 0,7864 | 0,7858 | 0,8245 | 68,73% → 70,23% |
| Zainteresowania | 0,6283 | 0,6275 | 0,6252 | 0,6354 | 71,19% → 71,51% |
| Napoje | 0,6058 | 0,6058 | 0,6057 | 0,6058 | 63,48% → 63,48% |

**Najmocniejszy wynik dotyczy potraw z owadami.** Poprawa RMSE względem średniej wyniosła 0,0311, przedział 95% od 0,0111 do 0,0515. Większość tego efektu tłumaczy ogólna gotowość do spróbowania. Względem ogólnej poprawki dodatkowy spadek RMSE wyniósł tylko 0,0006, z przedziałem obejmującym zero. Jednocześnie porządkowanie ofert poprawiło się o 1,49 p.p. z przedziałem od 0,29 do 2,69 p.p. Zysk kolejności jest ważny, bo mówi o wyborze między rzeczami. Przedziały obliczono z 2000 losowań całych osób testowych przy ustalonym treningu. Nie obejmują zmienności między nowymi badaniami i nie korygują wielokrotnych porównań.

W zainteresowaniach i napojach przedziały zysku RMSE względem średniej obejmują zero. Po usunięciu 18 rankingów z powtórzonymi rangami wynik napojów pozostaje nieprzekonujący. Użyto liniowego przekształcenia rang, więc ich odległości liczbowe są założeniem. Te wyniki nie uzasadniają narzucania jednej reakcji na nowość we wszystkich dziedzinach.

### Czy przenosi się na rzeczy nieobecne w danych?

Dodatkowo wyłączyliśmy z treningu i doboru regularyzacji całą ocenianą pozycję. Projektujemy średnią i wagi cech z pozostałych pozycji tego samego badania, używając podobieństwa embeddingów MiniLM i temperatury 0,065. Identyfikator służy wyłącznie powiązaniu wektora z odczytem. O wyborze domeny decyduje katalog gry. Test nie jest klasyfikacją dowolnego przedmiotu w otwartym świecie.

| Ukryta cała pozycja | Bez cech, z embeddingiem | Z cechami | Przedział 95% spadku RMSE |
|---|---:|---:|---:|
| Potrawy z owadami | 0,823 | 0,793 | +0,010 do +0,050 |
| Zainteresowania | 0,708 | 0,707 | −0,001 do +0,003 |

W osobnej próbie 1372 ankietowanych, którzy podali, że nigdy nie jedli owadów, model miał błąd 0,716 wobec 0,742 dla średniej. Trafność kolejności wzrosła z 70,27% do 72,01%. Jest to podzbiór tej samej ankiety. To dodatkowe kontrole po głównym pomiarze. Żaden zbiór nie zawiera zmian upodobań tych samych ludzi po kolejnych zdarzeniach. Dynamikę sprawdzamy w symulacji.

## Co się dzieje podczas gry

Zestaw obejmuje 73 pozycje ankietowe, 18 nowych opisów sytuacji i sześć kontroli z wcześniejszego pola sensorycznego. Nowe sceny nie mają ludzkich etykiet. Pomiary pokazują działanie mechanizmu. Nie można z nich wywnioskować, jak często mylą się ludzie.

- Przy wyłączonym wpływie cech siedmiu NPC zgadzało się na starcie we wszystkich 97 przypadkach. Po jego włączeniu różnili się w 28, w tym 26 z ocenami przekraczającymi próg w obie strony o więcej niż 0,01. Zmieniło się 36 decyzji dotyczących zainteresowań, 39 dotyczących nietypowego jedzenia i żadna w kontrolach. Z 75 zmian było 46 nowych odmów i 29 nowych akceptacji.
- Silna szkoda zmieniła cztery decyzje, wszystkie wobec innych ofert niż źródło szkody. Cztery słabe co krok zmieniły trzy. Pojedyncza słaba oraz cztery słabe co dziesięć kroków nie zmieniły ocen. Po 24 krokach przerwy pozostała jedna ósma pierwotnego przesunięcia. Krok trwa 3 sekundy gry, czas połowicznego zaniku to 24 sekundy.
- Jedna silna korzyść zmieniła 13 odmów w akceptacje, w tym 10 na innych ofertach. Po tej samej serii trzech szkód i czterech korzyści zmieniły się 34 decyzje, w tym 16 na ofertach spoza serii. To porównanie końca ze startem. Nie zliczamy wielokrotnie zmian w środku sekwencji.
- Opcja zmiany szerokości na podstawie cech włącza [wcześniejszą regułę](osobowosc_pola_pl.md). Po wspólnej serii zmieniła dodatkowo tylko dwie decyzje względem samej korekty początkowej. Wpływ szerokości pozostaje hipotezą gry. Uczenie z ankiet dotyczy punktu wyjścia.
- Dla wina i kapusty nie zastosowano współczynników z badania owadów. Po wspólnej szkodzie związanej z winem ocena kwaśno pachnącego wina spadła z +0,223 do około −0,076. Ślad zanika, więc po kilku kolejnych krokach ocena może wrócić powyżej zera.

Przy odmowie nie podajemy postaci ukrytego skutku. Czas nadal płynie. Poniżej znajduje się rozszerzenie diagnostyczne dla tych samych siedmiu okazji w tej samej kolejności. Próg dotyczy zarówno wyboru w danej chwili, jak i porównania początku i końca w obrębie wariantu. Wartość odmowy ustawiono w eksperymencie, bez przebudowy stanów chwilowych.

| Wartość odmowy | Doświadczone skutki / 49 | Decyzje zmienione względem własnego startu / 679 |
|---|---:|---:|
| +0,10 | 7 | 7 |
| 0 | 8 | 1 |
| −0,10 | 21 | 16 |
| −0,25 | 33 | 19 |

**Największa niewiadoma dla gry to kalibracja skali.** W polskim treningu średnia chęć próbowania nowych potraw wyniosła 0,825, a obawa 0,271. Postać o cechach po 0,5 jest względem tej grupy dość zachowawcza. Gdy eksperymentalnie uznaliśmy środek skali silnika za odpowiednik średniej w każdej domenie, liczba przeżytych skutków wzrosła z 8 do 15 przy odmowie wartej zero. To różne założenia o skali. Proponuję najpierw zebrać oceny postaci w scenach kalibracyjnych i ustalić, jakie zachowanie ma odpowiadać neutralnemu NPC. Nie zmieniałem domyślnych wartości ani plików postaci.

## Integracja i odtworzenie

[Moduł silnika](../engine/disposition.py) korzysta ze standardowej biblioteki Pythona. Funkcja `project` przygotowuje średnie i wagi dla opisów z jednego indeksu. Funkcja `personalize` odczytuje cechy istniejącej konfiguracji i wywołuje `prefill` przed `init_runtime`. Parametr `gain=0` daje kontrolę populacyjną. Zapis doświadczeń i dokładne nadpisania pozostają w oddzielnych strukturach. Dla świata z niezależnym polem `credit` i przygotowanymi powierzchniami wywołanie wygląda tak.

```python
from engine.disposition import personalize
from engine.runtime import init_runtime

cfg = personalize(cfg, interests, menu, unchanged=controls)
npc = init_runtime(cfg)
```

W [pełnym przykładzie](../eval/layers.py) pokazano przygotowanie świata i rzeczywiste kroki symulacji. Warianty są opcjonalne. Podgląd korzysta z zarejestrowanych wyników. Otwórz `build/Warstwy-pola.html`. Pliki z wynikami i wektorami pozwalają odtworzyć przebiegi bez sieci w środowisku deweloperskim.

```powershell
python -m eval.layers
python -m eval.layers_view
python -m pytest -q --runslow tests/test_layers.py
```

Pełne uczenie wymaga zależności `layers` i trzech oryginalnych archiwów. Skrypt czyta z pliku napojów tylko identyfikator grupujący, kody produktów, rangę i dwie odpowiedzi. Mimo rozszerzenia XLSX zawartość w tej wersji ma format Stata. Konwersja nie wymaga uruchamiania kodu dostawcy. Jeśli lokalny model MiniLM jest dostępny, nowe wektory można przygotować przez `python -m experiment.layer_world --embed`.

```powershell
New-Item -ItemType Directory -Force -Path build/human
curl.exe -fsSL "https://www.kaggle.com/api/v1/datasets/download/miroslavsabo/young-people-survey" -o build/human/young.zip
curl.exe -fsSL "https://data.mendeley.com/public-api/zip/4mdvfhrwrn/download/1" -o build/human/menu.zip
curl.exe -fsSL "https://data.mendeley.com/public-api/zip/z9pgh5h3py/download/2" -o build/human/beer.zip
python -m experiment.layer_fit
python -m eval.layers
python -m eval.layers_view
```
