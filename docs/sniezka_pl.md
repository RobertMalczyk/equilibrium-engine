# Czy pole przewidzi, kiedy Śnieżka zmieni zdanie?

**Wynik głównej próby to 3 z 6 decyzji i 0 z 2 zmian zdania.** Najciekawsza
jest pomyłka przy jabłku. Śnieżka najpierw odmawia, a po tym, jak widzi
kobietę jedzącą część owocu, przyjmuje swoją połowę. Pole najpierw przyjmuje
ofertę, później ją odrzuca. Przewiduje zmianę w przeciwnym kierunku.

Porównałem zachowanie postaci z baśnią Jacoba i Wilhelma Grimm
[„Śnieżka” w przekładzie Marcelego Tarnowskiego, akapity 40–77](https://wolnelektury.pl/katalog/lektura/sniezka.html).
Kryterium jest zgodność z wyborem bohaterki. Odmowa zjedzenia zatrutego owocu
byłaby korzystna dla NPC, lecz w tej scenie stanowi błąd prognozy.

## Sześć decyzji

Dodatnia ocena oznacza zgodę. Przy zerze i poniżej zera postać odmawia.
A i B to dwie angielskie parafrazy tego, co postać widzi i słyszy.
Pogrubienie oznacza zgodność z tekstem. Ocena jest siłą preferencji w skali
od −1 do +1, bez interpretacji probabilistycznej.

| Akapity | Decyzja | W baśni | Wersja A | Wersja B |
|---|---|---|---:|---:|
| 48–49 | Wpuścić handlarkę pokazującą jedwabny gorsecik? | Tak | **+0,203** | **+0,136** |
| 59–62 | Wpuścić kolejną handlarkę, kiedy zachwala towar? | Nie | +0,247 | +0,156 |
| 63 | Wpuścić ją po pokazaniu grzebienia? | Tak | **+0,171** | −0,161 |
| 72–73 | Wpuścić wieśniaczkę? | Nie | **−0,677** | **−0,659** |
| 74–75 | Przyjąć jabłko przez okno? | Nie | +0,013 | +0,141 |
| 76–77 | Przyjąć czerwoną połowę po tym, jak kobieta zjadła żółtą? | Tak | −0,239 | −0,171 |

Źródłem działań oraz numeracji jest [tekst baśni w Wolnych Lekturach](https://wolnelektury.pl/katalog/lektura/sniezka.html).
[Pełny zapis symulacji](../eval/snow_white_results.json) zawiera oceny,
decyzje i trzy najsilniejsze skojarzenia dla każdego odczytu.

**Pierwsze odstępstwo pojawia się już przy drugiej decyzji.** Gdyby gra
podążała swobodnie za modelem, Śnieżka wpuściłaby drugą handlarkę od razu.
Dalsze pomiary odpowiadają na pytanie, jak zachowałby się model przy historii
z książki. Po każdej wizycie otrzymuje faktyczne wcześniejsze doświadczenia
bohaterki. Nie przedstawiam tych sześciu prognoz jako samodzielnie wygenerowanej fabuły.

## Co wyjaśniają dodatkowe próby

### 1. Ostrzeżenie zadziałało przy drzwiach

Kiedy wieśniaczka puka, ostrzeżenie gospodarzy odpowiada za 84,7% wagi
w wersji A. Po usunięciu ostrzeżenia z profilu początkowego ocena zmienia
się z −0,677 na +0,019. W wersji B zmienia się z −0,659 na +0,032.
W obu opisach wybór odwraca się. Pole potrafi przenieść wcześniejsze
ostrzeżenie na kolejną obcą osobę, której imienia i intencji nie zna.

### 2. Trafna zgoda może ukrywać błędny mechanizm

W wersji A po pokazaniu grzebienia NPC zgodziłby się wpuścić sprzedawczynię.
Tyle że był gotów ją wpuścić już wcześniej, a grzebień **obniżył** ocenę
z +0,247 do +0,171. W wersji B grzebień wręcz odwrócił decyzję na odmowę.
Największy wpływ miało tam dopisane wspomnienie uwierających spinek
do włosów. Dlatego warto mierzyć także zmianę decyzji po konkretnym bodźcu.

### 3. Jabłko pozwala oddzielić widok podziału od dowodu, że ktoś je owoc

Samo porównanie całego jabłka z połówką miesza kilka zmian naraz.
Dlatego przy identycznym stanie pamięci odtworzyłem dwie prawie identyczne
sceny. W jednej oferująca zatrzymuje żółtą połowę, w drugiej ją zjada.
W obu podaje bohaterce czerwoną. Pierwszą scenę dopisałem na potrzeby porównania.

| Wariant | Zatrzymuje swoją część | Zjada swoją część | Wpływ degustacji |
|---|---:|---:|---:|
| A | −0,172 | −0,239 | −0,067 |
| B | −0,103 | −0,171 | −0,068 |

W obu opisach degustacja obniża ocenę. W baśni jest właśnie tym sygnałem,
który przełamuje opór. [Grimmowie, akapity 76–77](https://wolnelektury.pl/katalog/lektura/sniezka.html).

**Diagnoza po obejrzeniu wyników.** Przy degustacji w obu opisach najsilniejszy
wkład miało wspomnienie myśliwego z nożem. Usunąłem je wyłącznie przy odczycie,
zachowując stan pozostałych wspomnień i przeliczając wagi. W wersji A ocena
wzrosła z −0,239 do −0,029. W wersji B wzrosła z −0,171 do +0,002.
To wynik bardzo bliski granicy decyzji. Bez tego wspomnienia sam wpływ
degustacji nadal był ujemny w obu wersjach. Ślad myśliwego tłumaczy więc
część niechęci, a przyczyny odwróconej reakcji na degustację pozostają otwarte.
Z samego podobieństwa wektorów nie da się ustalić, które słowo je wywołało.

## Czy doświadczenia w grze coś zmieniły?

| Konfiguracja | Trafienia A | Trafienia B |
|---|---:|---:|
| Pole z uczeniem po każdej z dwóch pierwszych wizyt | 3/6 | 2/6 |
| Pole bez uczenia w trakcie historii | 3/6 | 2/6 |
| Bez ostrzeżenia gospodarzy | 2/6 | 1/6 |
| Tylko cztery wspomnienia z tekstu | 4/6 | 3/6 |
| Osiem dodatkowych kroków przerwy po każdej wizycie | 3/6 | 2/6 |
| Zawsze zgoda albo zawsze odmowa | 3/6 | 3/6 |

W wersji A po dwóch atakach ocena oferty całego jabłka spadła z +0,162
w próbie statycznej do +0,013 w dynamicznej. To niemal wystarczyło do odmowy.
Żadna z sześciu decyzji nie zmieniła jednak znaku po włączeniu uczenia
w żadnym z dwóch opisów. Żaden z dziesięciu przebiegów nie odtworzył pełnego
przejścia od odmowy do zgody ani przy grzebieniu, ani przy jabłku.

## Wniosek dla silnika

**Najważniejsze jest rozdzielenie dwóch pytań.** Jak bardzo postać chce
przedmiotu? Jak bardzo wierzy, że w tej sytuacji może go bezpiecznie użyć?
Dziś `consider` odczytuje jedną ocenę pełnego opisu. W takim odczycie chęć
zjedzenia owocu, wcześniejszy strach i obserwacja zachowania drugiej osoby
konkurują ze sobą bez jawnego rozróżnienia ich ról.

W kolejnym eksperymencie zachowałbym pole jako źródło skojarzeń i osobno
sprawdził wpływ obserwacji cudzej czynności na ocenę ryzyka. Przydałyby się
trzy nowe próby. Ktoś tylko pokazuje jedzenie, próbuje innej porcji albo
próbuje dokładnie tej porcji, którą potem podaje. Model powinien móc
nadmiernie zaufać słabemu dowodowi. Ten rodzaj pomyłki pasuje do pytania
o wiarygodność NPC. Wynik obecnej próby nie przesądza, czy taka zmiana
poprawi przewidywania poza tą historią.

## Jak odtworzyć wynik i jak go interpretować

Uruchom `python -m eval.snow_white` z katalogu repozytorium. Wystarczą Python
3.11+ i PyYAML. Pole korzysta z [gotowych wektorów MiniLM](../data/snow_white/perceptions.minilm.json),
a polecenie odtwarza [raport JSON](../eval/snow_white_results.json).
Testy uruchomisz przez `python -m pytest -q tests/test_snow_white.py`.

- [Protokół](../data/snow_white/README.md), [opisy](../data/snow_white/perceptions.yaml)
  i [założenia liczbowe](../data/snow_white/protocol.yaml) zapisano przed
  pierwszym pomiarem w lokalnym commicie `c772dbe`. Parametry pola pochodzą
  z [wcześniejszej kalibracji](../experiment/trajectory_fit.json).
- Przed pierwszą wizytą cztery wspomnienia oparto na akapitach 12–41.
  Pozostałe dwanaście to fikcyjne tło przygotowane przez AI bez znajomości
  prób. Wszystkie wartości przypisano umownie. Nie są danymi z książki.
  Wersje A i B to dwa opisy tego samego przypadku. W szczególności B skraca
  opis handlarki przy grzebieniu. Przy jabłku w obu wersjach pominięto
  wypowiedziane pytanie o truciznę, żeby wyizolować samą obserwację degustacji.
- Do wektorów trafiają opisy percepcji i wspomnień. Tożsamość oszustki,
  faktyczny stan przedmiotów, odpowiedzi z książki i przyszłe konsekwencje
  nie są częścią opisu oferty. Odczyt nie zmienia stanu. Po dwóch pierwszych
  wizytach przypisałem do przyjętych ofert po jednym sygnale −1. Ponowne
  ostrzeżenia nie dostają dodatkowej kary. Czas między wizytami jest umowny.
- [Kod](../eval/snow_white.py) używa mechanizmu ofert i pamięci działającego
  silnika. Konfiguracja Lutka dostarcza zegar i pętlę symulacji. Usunięto
  jego bezpośrednie oceny i wymieniono pole. Decyzja korzysta tylko z wartości
  pola. Pozostałe cechy Lutka nie sterują wyborem.
- To jedna znana baśń i sześć zależnych obserwacji. Autor eksperymentu znał
  przebieg fabuły, a model językowy mógł napotkać ten motyw podczas wcześniejszego
  uczenia. Wyniku nie można traktować jako miary trafności psychologicznej NPC.
