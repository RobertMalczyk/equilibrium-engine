# Jak wyuczyć pole przed pierwszym doświadczeniem NPC

Kolejny eksperyment sprawdza [jak cechy NPC i doświadczenia zmieniają wyuczone pole](warstwy_pola_pl.md).

W tej próbie karczmarz podaje kielich czerwonego wina. Postać widzi barwę i czuje zapach. Nie dostaje informacji o tym, czy wino jej zaszkodzi. Ocena mówi, jak bardzo ją do niego ciągnie. Dopiero po wypiciu może pojawić się skutek.

| Obserwacja przed pierwszym doświadczeniem | Ocena postaci bez podanych upodobań |
|---|---:|
| Kielich czerwonego wina | +0,414 |
| To samo wino, ostry zapach octu | +0,223 |
| To samo wino, kolor czarny jak atrament | −0,207 |
| To samo wino, czarny kolor i odór siarki przypominający stare jajka | −0,646 |
| Świeża kapusta, bez dodatkowych wskazówek → zapach octu | +0,436 → +0,140 |
| Kapusta pod solanką, bez dodatkowych wskazówek → zapach octu | +0,427 → +0,616 |

Przy progu 0 postać wciąż może skusić się na kwaśno pachnące wino. Model rozróżnia konteksty kapusty, choć w obu przypadkach nadal byłaby gotowa ją zjeść. W tej próbie odór zjełczałego tłuszczu przy cielęcinie dał −0,620. Nie uzyskaliśmy powszechnego nasycenia przy −1. Wartości graniczne są dostępne, ale brak empirycznych podstaw do przypisywania ich wszystkim osobom.

**Co jest mierzone.** Ludzie oceniali zainteresowania i zwykłe produkty. Zapach i wygląd w konkretnym kontekście to osobne, syntetyczne zadanie. Wyniki w powyższej tabeli są prognozami gry. Wino nie było pozycją ankiety. Kategoria kapusty była, obie sytuacje z kapustą były wyłączone z uczenia korekty. Ten eksperyment nie ustala rzeczywistego prawdopodobieństwa zatrucia ani uniwersalnych reakcji ludzi.

[Założenia przed pomiarem](../data/human/README.md) · [Wyniki uczenia](../data/human/report.json) · [Test nowych rzeczy](../data/human/unseen.json) · [Odczyty silnika](../data/human/inn.json)

## 1. Pole preferencji z odpowiedzi ludzi

Dwie niezależne populacje. Nie przypisujemy komuś upodobań żywieniowych na podstawie ankiety muzycznej.

| Źródło | Oceny | Trening / walidacja / test |
|---|---:|---:|
| [Miroslav Sabo, Young People Survey](https://www.kaggle.com/datasets/miroslavsabo/young-people-survey) · 62 zainteresowania | 62 332 | 707 / 151 / 152 osoby |
| [Xu, Tieland i Liem, Mendeley Data, v1](https://data.mendeley.com/datasets/t62phbt8gf/1) · 26 rodzajów jedzenia | 4 082 | 109 / 24 / 24 osoby |

Dla jedzenia odczytano odpowiedzi o lubieniu, pomijając kolumny częstotliwości spożycia. Zastosowaliśmy własne kryterium kompletności i kontroli uwagi z [protokołu](../data/human/README.md). Stąd 157 osób, mniej niż w opisie całego badania. Nie wykorzystujemy danych identyfikujących. Skale 1–5 i 1–9 przeliczamy liniowo na [−1, 1]. Odpowiedzi porządkowe traktujemy jak odległości liczbowe. To założenie modelu. Różnice kulturowe i wiekowe ograniczają uogólnianie tych wyników.

Z odpowiedzi treningowych wyznaczamy średnią μ każdej pozycji i macierz współzmienności K po odjęciu średnich. Braki w treningu mają zerowe odchylenie. W ocenie pomijamy nieudzielone odpowiedzi. Szukamy liczby składowych rozkładu własnego i siły regularyzacji na walidacji. W obu ankietach wygrała pełna macierz z regularyzacją 0,05. Współrzędne wynikają z danych. Nie nadajemy osiom nazw.

Dla znanych preferencji S i ocen y obliczamy prognozę

```text
μ + K[:, S] × solve(K[S, S] + λI, y − μ[S])
```

Ograniczamy wynik do [−1, 1]. Puste S daje średnią. Nie trzeba szukać w pamięci zdarzenia dotyczącego każdej przewidywanej rzeczy. Służy do tego [estymator preferencji](../experiment/population.py). Wyniki są deterministyczne.

### Jak dobrze odtwarza brakujące oceny nowej osoby

Błąd RMSE na niewidocznych odpowiedziach, mniej znaczy lepiej. Przy każdej liczbie wskazówek modele dostają te same ujawnione oceny. Średnia dla rzeczy jest liczona tylko na osobach treningowych. Model tekstowy przenosi odchylenia od średniej według podobieństwa embeddingów.

| Zbiór i podane oceny | Średnia rzeczy | Ogólna skłonność osoby | Podobieństwo tekstu | Wyuczone zależności |
|---|---:|---:|---:|---:|
| Zainteresowania, 1 | 0,628 | 0,624 | 0,624 | 0,622 |
| Zainteresowania, 5 | 0,627 | 0,619 | 0,617 | 0,602 |
| Zainteresowania, 12 | 0,626 | 0,612 | 0,606 | 0,576 |
| Jedzenie, 1 | 0,540 | 0,541 | 0,541 | 0,525 |
| Jedzenie, 5 | 0,545 | 0,531 | 0,511 | 0,487 |
| Jedzenie, 12 | 0,547 | 0,508 | 0,479 | 0,452 |

Przy pięciu ocenach spadek RMSE względem średniej rzeczy wyniósł około 4% i 11%. Przedziały 95% dla bezwzględnego spadku RMSE z 2000 losowań całych osób wyniosły 0,018–0,032 i 0,021–0,101. Obejmują niepewność próby testowej przy ustalonym treningu i zestawie pytań. Przy jednej podpowiedzi dla jedzenia przedział obejmuje zero. Każdy wariant ma tylko jeden losowy zestaw ujawnionych ocen na osobę. Zmiana liczby wskazówek zmienia też zawartość zbioru ukrytego.

**Taniec.** Przejście od skrajnej niechęci do tańca do skrajnej sympatii podnosi prognozę dla słuchania muzyki z +0,841 do +0,930. Większość badanej grupy i tak lubi muzykę. Błąd na nowych osobach wzrósł z 0,342 do 0,343. Dla muzyki tanecznej prognoza zmienia się z −0,074 do +0,295, a błąd spada z 0,558 do 0,541. Kierunek skojarzenia nie przesądza o jego przydatności.

**Jedzenie.** Przy zmianie oceny steku od −1 do +1 prognoza jagnięciny przesuwa się od −0,861 do +0,729. Błąd na 24 osobach spada z 0,731 do 0,484. Nie ma tu odpowiedzi o lubieniu samej czynności jedzenia, więc nie możemy wywnioskować, że miłośnik mięsa ogólnie bardziej lubi jeść.

## 2. Czego nie da się wyciągnąć z samej nazwy

Po ukryciu całej pozycji ankiety sprawdziliśmy, czy podobieństwo semantyczne odtworzy jej średnią w nowej grupie. Dobór parametrów również wyłącza tę pozycję. Bez informacji o osobie wynik był bliski średniej pozostałych pozycji. Dla zainteresowań RMSE zmienił się z 0,3499 do 0,3497, dla jedzenia z 0,2347 do 0,2353.

W dodatkowym [eksperymencie z pięcioma podpowiedziami](../experiment/unseen.py) ukrywamy całe grupy pozycji ankiety, również w danych treningowych. Każdy z pięciu podziałów stosuje wewnętrzną walidację na czterech częściach pozostałych pozycji. Model zna pięć preferencji nowej osoby. Przewiduje jej upodobania w zachowanym katalogu i przenosi je na wektory nieznanych pozycji za pomocą regresji grzbietowej z jądrem. Miarą jest tu błąd pojedynczych odpowiedzi, więc wyniki nie są porównywalne z poprzednim akapitem.

| Nowa osoba i nowa rzecz | Jedna średnia wszystkich ocen treningowych | Średnia prognoz profilu dla znanych rzeczy | Sąsiedztwo tekstowe | Regresja na embeddingach |
|---|---:|---:|---:|---:|
| Zainteresowania | 0,715 | 0,706 | 0,695 | 0,685 |
| Jedzenie | 0,578 | 0,565 | 0,544 | 0,536 |

Regresja pokonała średnią prognoz profilu w każdym z pięciu podziałów obu ankiet. Ta próba była dodatkowa, po obejrzeniu wyników głównego testu. Każdy podział korzysta z tych samych osób testowych. Do potwierdzenia potrzeba nowych grup i nowych produktów. W podglądzie gospody przy zerze lub jednej odpowiedzi używamy interpolacji tekstowej. Wariant regresji z pięcioma podpowiedziami jest dostępny osobno przez `populate(..., project_new=True)`.

## 3. Obiekt w sytuacji i bieżące wrażenie

Model dostaje dwa oddzielne embeddingi MiniLM po 384 współrzędne. Pierwszy opisuje obiekt w sytuacji, na przykład liście w misce albo w słoju z solanką. Drugi zawiera obserwację. Stosujemy ten sam enkoder co w poprzednich próbach, z zamrożonymi wagami. Nie kodujemy specjalnej osi dla zapachu, trucizny ani kiszonki.

[Macierz ocen projektowych](../data/human/situations.txt) zawiera korekty w dziesiątych częściach punktu względem zwykłej wersji. Są to ręczne, syntetyczne założenia projektowe. Każdy wiersz odpowiada sytuacji. Kolejność dziesięciu kolumn odpowiada kolejnym wierszom [opisów wrażeń](../data/human/senses.txt). Cztery pierwsze parafrazy służą do uczenia, piąta do walidacji, szósta do testu. W treningu mamy 48 × 10 = 480 ocen i 1920 wersji tekstowych. Walidacja ma 12 × 10, test 16 × 10. Żaden opis sytuacji ani całe zdanie sensoryczne nie powtarza się między zbiorami. Typy bodźców są znane. Test obejmuje również przedmioty spoza jedzenia i mierzy dla nich wyłącznie korektę.

Optymalizacja porównuje samą obserwację, sumę niezależnych wpływów i interakcję. Na każdą parę jąder sprawdzamy 400 zestawów parametrów szerokości i regularyzacji. Po walidacji zapisujemy macierz W o wymiarach 49 × 41. Wektory u i v to podobieństwa jądrowe do opisów treningowych z dodatkową stałą. Dla nowej obserwacji obliczamy

```text
ocena = ogranicz(preferencja osoby + uᵀ W v, −1, 1)
```

| Model | RMSE korekty na walidacji | RMSE w teście | Prawidłowa kolejność przy tym samym bodźcu |
|---|---:|---:|---:|
| Tylko bodziec | 0,366 | 0,380 | 297 remisów |
| Suma | 0,326 | 0,353 | 224/297 |
| Interakcja | 0,272 | 0,307 | 275/297 |

Pary wybrano diagnostycznie tam, gdzie dwie korekty projektowe dla tej samej obserwacji różnią się co najmniej o 0,6. Pary współdzielą sytuacje. To wynik odtwarzania intencji autora. Nie jest to trafność przewidywania zachowania człowieka. Czarny kolor i zapach razem są jednym zdaniem sensorycznym, a podobne połączenie występowało w treningu. Nie sprawdziliśmy wszystkich nowych kombinacji niezależnych bodźców.

## 4. Powiązanie z grą

[Próba w gospodzie](../eval/human_field.py) wylicza 143 oceny na profil. [prefill](../engine/credit.py) podkłada je jako początek istniejącego pola z niezależnym przypisywaniem skutków. Nie dodaje dokładnych wpisów. Zapis doświadczeń i oczekujące ślady pozostają puste. NumPy i enkoder nie działają w pętli gry. Pętla nadal wywołuje `consider`, `on_contact` i `tick`. Profil Branic dostarcza konfigurację silnika, w podglądzie jego wcześniejsze preferencje zastępuje nowy model populacyjny.

W obu gałęziach postać wypija zwykłe wino o ocenie +0,414 i odczuwa ten sam skutek −1 z impactem 1. Zmieniamy wyłącznie opis skutku.

| Odczyt | Przed | Po opisie „napój” | Po opisie „czerwone wino karczmarza” |
|---|---:|---:|---:|
| Zwykłe wino | +0,414 | +0,114 | +0,114 |
| Wino o zapachu octu | +0,223 | −0,077 | −0,076 |
| Zwykła kapusta w solance | +0,427 | +0,139 | +0,427 |
| Woda ze studni | +0,407 | +0,107 | +0,404 |

Pierwszy opis daje kontrast −0,129 przy progu 0,07. Silnik obciąża czynność. Podobieństwo opisów łyku i kęsa wynosi 0,413, powyżej obecnego środka odpowiedzi dla czynności 0,30. Stąd szeroki wpływ. Po doprecyzowaniu obserwacji kontrast rośnie do +0,340 i zmiana skupia się na winie. Druga gałąź jest diagnozą po wykryciu problemu. Błąd nadmiernego przenoszenia po ogólnym opisie pozostaje otwarty.

## Jak odtworzyć

Podgląd i testy korzystają z zapisanych parametrów oraz wektorów. Z katalogu repozytorium wykonaj poniższe polecenia w środowisku z zależnościami deweloperskimi.

```powershell
python -m eval.human_field
python -m eval.population_view
python -m pytest -q tests/test_population.py
```

Otwórz `build/Pole-poczatkowe.html`. Sam HTML działa offline. Aby ponownie dopasować model do ankiet, potrzebne są NumPy i openpyxl oraz dwa oryginalne archiwa, których nie dołączamy do projektu.

```powershell
New-Item -ItemType Directory -Force -Path build/human
curl.exe -fsSL "https://www.kaggle.com/api/v1/datasets/download/miroslavsabo/young-people-survey" -o build/human/young.zip
curl.exe -fsSL "https://data.mendeley.com/public-api/zip/t62phbt8gf/download/1" -o build/human/food.zip
python -m experiment.human_fit
python -m experiment.unseen
python -m eval.human_field
python -m eval.population_view
```

Pełne dopasowanie główne z zapisanymi embeddingami zajęło w jednym uruchomieniu na tym PC około 3 sekund. To mała próba, bez uczenia enkodera. Aby odbudować embeddingi, użyj lokalnie dostępnego modelu określonego w [build_semantic.py](../experiment/build_semantic.py) oraz poleceń `python -m experiment.human_data` i `python -m eval.human_field --embed`.

**Kolejny test.** Zebrać od tych samych osób oceny zwykłych potraw i losowanych kombinacji barwy, zapachu oraz sposobu przygotowania. Rozdzielić ludzi, rodziny produktów i zestawy wrażeń. Sprawdzić również rozrzut odpowiedzi. Pozwoli to zastąpić autorską korektę empiryczną oraz odróżnić indywidualny gust od błędnej oceny przyczyny po szkodzie.
