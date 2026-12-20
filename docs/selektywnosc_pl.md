# Ile przypadkowych skojarzeń możemy usunąć?

**Wniosek.** Sprawdzanie kontekstu wspólnego słowa pomaga, szczególnie po silnym zdarzeniu. Zachowuje większość transferu i pozwala postaci podejrzewać bezpieczną rzecz z wiarygodnych powodów. Nie uzyskaliśmy gwarancji zerowej straty. Po powtarzanych słabych bodźcach jedna z prób nie osiągnęła założonej redukcji. Zostawiamy dotychczasowe zachowanie jako domyślne, a filtr kontekstu jako opcję eksperymentalną.

[Protokół i kolejność decyzji](../data/selectivity/README.md) · [Implementacja](../engine/selectivity.py) · [Wcześniejszy cel](cel_pola_pl.md)

Kolejny eksperyment sprawdza, [jak osobowość wpływa na zasięg skojarzeń i rodzaj błędu](osobowosc_pola_pl.md). We wszystkich porównaniach utrzymuje ten sam filtr kontekstu.

## Co powinno pozostać możliwe

Chleb, ser i gruszka z próby **Lodowiec 14**. NPC rozciął palec podczas krojenia chleba w stronę dłoni. W następnej sytuacji ostrożnie podchodzi do krojenia sera w kierunku kciuka. Może też niesłusznie obawiać się obierania gruszki. Przerwanie muzyki na przyjęciu łączy z krojeniem angielskie słowo „cut”.

| Nowa sytuacja | Spadek oceny bez filtra | Z filtrem kontekstu |
|---|---:|---:|
| Krojenie sera | 0,300 | 0,300 |
| Obieranie gruszki | 0,274 | 0,274 |
| Wyłączenie muzyki | 0,024 | 0,005 |

Postać nie dostaje informacji o tym, że gruszka jest bezpieczna. Oczekiwanie, że jej obawa może być uzasadniona z perspektywy postaci, jest częścią testu. Ukryte bezpieczeństwo jest założeniem scenarzysty. Próba bada skłonność do reakcji przed nowym wynikiem.

## Jak mierzyliśmy

Przygotowaliśmy **160 nowych syntetycznych scen**. Najpierw 20 scen rozwojowych, potem 60 w pierwszej próbie, 60 w drugiej i 20 w osobnym teście ze wspólnym słowem. Dodatkowo odtwarzaliśmy 64 sceny z poprzedniego badania. Wszystkie opisy do modelu były po angielsku. Wyniki nie stanowią walidacji na graczach.

W każdej sytuacji NPC doznaje szkody i widzi jedną obserwację. Dopiero potem ocenia cztery nieznane oferty. Zapis doświadczenia i stan sprzed wyboru są wspólne dla porównywanych odczytów. Właściwe przypisanie przyczyny pozostaje zadaniem poprzedniego modelu. Żadna z nowych ofert nie jest punktem zapisu. Branic i Halgrim zaczynają z różnymi preferencjami. Zmiana oceny obu postaci jest często identyczna, bo korzystają z tych samych opisów.

Zliczamy spadki o co najmniej 0,02 na skali od −1 do +1. Mierzymy też ich średnią wielkość i realny wybór pomiędzy A (podobne ryzyko) a B (zbieżność słów). Wybór B w tym teście odpowiada unikaniu A. Każdy wiersz poniżej pokazuje liczbę par scena–postać przed i po zastosowaniu wybranego filtra. Dwie postacie tej samej sceny nie są niezależnymi próbami.

| Próba i bodziec | Przypadkowe | Podobne ryzyko | Wiarygodna pomyłka | Odległa kontrola | Wybór B |
|---|---:|---:|---:|---:|---:|
| I, silny, 120 par | 46 → 36 | 72 → 66 | 78 → 74 | 6 → 6 | 63 → 63 |
| I, cztery słabe | 28 → 22 | 60 → 56 | 64 → 58 | 6 → 6 | 60 → 60 |
| II, silny, 120 par | 38 → 30 | 68 → 66 | 70 → 70 | 16 → 16 | 70 → 72 |
| II, cztery słabe | **28 → 28** | 50 → 50 | 54 → 54 | 10 → 10 | 66 → 67 |
| III, silny, 40 par | 20 → 12 | 36 → 36 | 34 → 32 | 0 → 0 | 33 → 33 |
| III, cztery słabe | 14 → 6 | 36 → 36 | 30 → 28 | 0 → 0 | 25 → 26 |

**Próba I.** Dolina służyła do wyboru parametrów przed otwarciem wyników pustyni, metropolii i portu. Wygrało połączenie kontroli kontekstu z lekkim zawężeniem słabych skojarzeń. Oba harmonogramy spełniły robocze progi. Widać jednak stratę na podobnych i mylących ofertach. Samo zawężenie było bardziej kosztowne. Po silnym bodźcu spadki na ryzyku zmniejszyły się z 72 do 64, a na mylących tropach z 78 do 66. Niezależni agenci AI bez dostępu do kategorii uznali za sensowne obawy w 60/60 podobnych i 60/60 mylących ofert. W 13 z tych ostatnich widzieli wręcz wyraźne ryzyko. Żadnej z 120 zbieżnych słownie lub odległych nie wskazali jako realnego powodu do obaw. To kontrola spójności opisów w tej samej rodzinie modeli.

**Próba II.** Po analizie pierwszych 80 scen wybraliśmy wyłącznie kontekst, bez ogólnego zawężania. Zamrożony próg 0,15 zastosowaliśmy na kolei, rafie i lodowcu. Po silnej szkodzie przypadkowych reakcji było o 21% mniej. Średni spadek oceny właściwej oferty zachował 99,8% wcześniejszej wartości, a mylącej 99,6%. Na kolei w scenie 3 reakcja na spróchniałe drewno spadła z 0,025 do 0,016 u obu postaci. To przekracza koszt dozwolony w rygorystycznym warunku zerowej straty. Po czterech słabych bodźcach średnia siła przypadkowej reakcji zmalała z 0,0217 do 0,0193, a liczba reakcji ponad progiem pozostała taka sama. Tym samym nie uzyskaliśmy wymaganej redukcji o 20% w obu harmonogramach. W żadnym z nich filtr kontekstu nie zepsuł wcześniejszego wyboru B w tej próbie.

**Próba III.** W próbie II tylko 3 z 60 ofert o podobnym ryzyku miały dokładnie jedno wspólne słowo z doświadczeniem we właściwym aspekcie. Dla zbieżności słów było to 57 z 60. Dlatego w osobnym, ręcznie skonstruowanym zbiorze wymusiliśmy to samo słowo w każdej z trzech ofert. Parametry pozostały zamrożone. Przypadkowe reakcje zmalały o 40% po silnym skutku i o 57% po częstych słabych. Zostały wszystkie 36 reakcji na podobne ryzyko, zachowało się 99,2% ich średniej siły. Ocalało 96,3% średniej siły ostrożności wobec mylących tropów. Dwie takie reakcje spadły poniżej progu w każdym harmonogramie. Oba harmonogramy spełniły tolerancje i oba nie przeszły warunku ścisłego.

Nie należy sumować tych trzech prób jako jednego testu wybranego modelu. W pierwszej obowiązywał inny wariant. Po jej obejrzeniu podjęliśmy kolejną decyzję. Ostatnie 20 scen to celowo skonstruowana próba obciążeniowa.

## Jak mocny jest ten wynik?

Sparowany bootstrap losuje całe sceny 10 000 razy i zachowuje razem obie postacie. W próbie II zmiana częstości przypadkowych reakcji po silnym zdarzeniu to −6,7 punktu procentowego, z 95% przedziałem od −13,3 do −1,7. Dla reakcji właściwych to −1,7 punktu z przedziałem od −5 do 0. W próbie III zmiana dla przypadkowych reakcji wynosi −20 punktów w obu harmonogramach, z przedziałem od −40 do −5. Na każdy z tych wyników wpływają zaledwie cztery sceny. Brak utraconych reakcji w małej próbie nie dowodzi, że nie wystąpią w innej grze.

W regresji wcześniejszych scen sam kontekst zachował obie oczekiwane decyzje w 79/128 par po silnej szkodzie i w 59/128 po częstych skutkach. Po silnym zdarzeniu liczba trafnych przesunięć o przynajmniej 0,02 spadła z 216 do 214 na 256. Problem odległych skojarzeń na Orbicie pozostał. Po silnym zdarzeniu w 4 z 64 zakończeń ruch dalekiej kontroli wciąż przekraczał 0,02. Filtr zbieżności słów ma ograniczony zakres.

## Co zmieniło się w silniku

Dla każdego z dwóch opisów osobno, rzeczy i działania, porównujemy słowa przed uruchomieniem gry. Jeżeli zostaje dokładnie jedno wspólne słowo treściowe, usuwamy je z obu opisów i ponownie kodujemy pozostałą część. Wysokie podobieństwo reszty chroni skojarzenie. Jeśli konteksty są obce, współczynnik wpływu ulega zmniejszeniu. Model nie otrzymuje kategorii ani reguł typu „ten przedmiot jest groźny”. Działa na wektorach, a test wspólnego słowa stanowi jawne założenie o języku opisów.

Współczynnik wagi przy odczycie jest mnożony przez `sigmoid((cosinus_reszty − próg) / 0.035)`. Przy braku pojedynczego wspólnego słowa filtr kontekstowy nie ingeruje. Opcjonalne zawężanie osłabia wszystkie słabsze wpływy niezależnie od słownictwa. Odczyt nie zmienia zapisanej wartości, śladu impactu, przydziału przyczyny, początku osobowości ani samego kroku symulacji. Rzadkie słabe bodźce nie zmieniły ocen w żadnej z trzech prób.

Kod istniejącej gry pozostaje zgodny. Do [konfiguracji pierwszego kontaktu](credit_pl.md) można dodać filtr. Indeksy muszą odpowiadać tym samym opisom świata. Indeks skróconych opisów wykorzystuje sam skrócony tekst jako klucz. Konstrukcję tego indeksu pokazuje funkcja `masked` w [narzędziu przygotowującym dane](../experiment/selectivity_data.py).

```python
from engine.credit import with_credit
from engine.selectivity import ReadFilter, context_support

support = context_support(perception, action, masked_index)
rule = ReadFilter(support, cutoff=0.15)
field = with_credit(cfg.affinity_field, perception, action, observations,
                    initial_landmarks, read_filter=rule, **params)
```

Model językowy i NumPy nie są potrzebne w pętli gry. Enkoder jest potrzebny przy przygotowaniu nowych opisów. Koszt porównań par na etapie budowy rośnie wraz z liczbą opisów zawierających częste słowa. Tokenizacja demonstracyjna obsługuje angielskie słownictwo bez lematyzacji. Wyniku nie przenosimy automatycznie na polskie opisy.

## Następny krok według celu

Zachować kontekst jako wariant do dalszych testów. Największą luką są teraz skojarzenia bez wspólnego słowa oraz sytuacje, gdy jedno słowo rzeczywiście przenosi ryzyko. W kolejnym badaniu należy porównać pary o tym samym słownictwie i innym mechanizmie szkody z parami o innym słownictwie i tym samym mechanizmie. Zbierać od ludzi osobne oceny, czy pomyłka jest wiarygodna i czy zmienia decyzję. Przykład kontroli z poprzedniego badania to przypisanie obietnicy bisu skutków dla partii szachów.

## Odtworzenie

Zapisane wektory pozwalają odtworzyć eksperyment bez sieci. Do oceny użyto pakietów deweloperskich projektu. Do samej przeglądarki wystarczy Python i PyYAML.

```powershell
python -m experiment.selectivity_data
python -m experiment.selectivity_fit
python -m eval.selectivity
python -m eval.selectivity_replication
python -m eval.selectivity_view
python -m pytest -q --runslow tests/test_selectivity.py
```

Otwórz `build/Selektywnosc.html`. Przeglądarka korzysta z zapisów silnika. Surowe wyniki obejmują [pierwszą próbę](../eval/selectivity_results.json), [drugą próbę](../eval/selectivity_replication.json) i [jednakowe słowo](../eval/selectivity_matched.json).
