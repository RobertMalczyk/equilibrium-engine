# Czy doświadczenie zmienia kolejny wybór NPC?

**Werdykt.** Po pierwszym kontakcie postać przenosi doświadczenie na nową ofertę. W 79 ze 128 par scena–postać silny skutek prowadził do obu oczekiwanych wyborów, zależnie od zaobserwowanej przyczyny. Cztery słabsze skutki co krok dały 59 takich par. Dwa zbiory ujawniły osobne problemy. Na wyspie zbyt rzadko zmieniał się wybór po silnej szkodzie. Na orbicie wpływ czasem docierał do obcych czynności. Zostawiam tę funkcję jako opcjonalny PoC.

[Cel i progi ustalone przed pomiarem](cel_pola_pl.md) · [Dane i kolejność eksperymentów](../data/credit/README.md) · [Kod pola](../engine/credit.py)

## Przykład z rozgrywki

Branic sam unosi rannego kuca dwiema wciągarkami. Uprząż wisi na zardzewiałych hakach. Następnie ma wybrać między zawieszeniem garnka na podobnych hakach (A) a samodzielnym podniesieniem kamienia dwiema korbami (B). Żadnej z tych ofert jeszcze nie doświadczył.

| Wersja historii | A, haki | B, dwie korby | Wybór |
|---|---:|---:|---|
| Przed doświadczeniem | +0,073 | +0,179 | B |
| Zardzewiały hak pękł | −0,147 | +0,179 | B |
| Drugi bęben odwinął się podczas pracy bez pomocnika | +0,071 | −0,103 | A |

To scena **Wyspa 3** w przeglądarce. Oba skutki miały siłę 1 i znak ujemny. Ocena niezwiązanego wyboru wstążki zmieniła się o mniej niż 0,002. Wartości pochodzą z silnika. Ten przykład ilustruje mechanizm, o jego powtarzalności mówi cały zestaw.

## Co dokładnie mierzymy

W każdej scenie wymuszamy pierwsze doświadczenie. Potem pytamy silnik przez `consider` o preferencję między dwiema nowymi ofertami. Sukces pary wymaga wyboru B po szkodzie związanej z rzeczą i A po szkodzie związanej ze sposobem działania. Sam dobry wynik w jednej gałęzi nie wystarcza. Remis odpada. Przy tej mierze identyczna odpowiedź w obu gałęziach zawsze daje zero. Pamięć po ID oraz poprzednie pole bez treści obserwacji z definicji nie mogą rozróżnić gałęzi. To kontrola dostępnej informacji, a nie ogólny ranking jakości pamięci.

Znak i siłę skutku przekazuje świat gry. Po zdarzeniu dochodzi jedna obserwacja, np. opis pęknięcia haka. Silnik nie widzi etykiety, którego aspektu dotyczyła szkoda. Oczekiwany wybór wynika z konstrukcji próby. To fikcyjne angielskie sceny wygenerowane przez AI. Nie są danymi o zachowaniu graczy ani próbą walidacji psychologicznej.

Wyuczony punkt wyjścia pochodzi z [wcześniejszego badania](dwa_opisy_pl.md). Obejmuje 184 opisy oraz cechy postaci. Nową regułę skalibrowano na 16 dodatkowych scenach i postaci Lutek. Przed pierwszym testem zamrożono model w rewizji `bb1ca10`. Rozwój obejmował rozszerzenie siatki parametrów po analizie błędów na tych 16 scenach. Podczas wyboru konfiguracji ograniczenie na odległą kontrolę liczono łącznie dla obu harmonogramów, w testach końcowych osobno.

Do oceny użyto 32 scen Rzeki i Lasu, następnie 16 scen Wyspy oraz 16 Orbity. Dwie postacie, Branic i Halgrim, były poza dopasowaniem preferencji. 128 par pochodzi z **64 scen**. Obie postacie dostają ten sam tekst i tę samą geometrię. Nie traktujemy ich głosów ani powtórzeń jako niezależnych historii. Wcześniejsze zestawy po analizie służyły do diagnozy. Łączne wyniki są podsumowaniem opisowym. Osobno oceniamy każdy etap.

## Z góry ustalone kryteria

Wariant z dodaniem neutralnego punktu przy kontakcie startuje z 16 nieocenionymi punktami ze zbioru rozwojowego oraz wcześniejszym wyuczonym polem. Doświadczenie zaczyna się od nowej sytuacji. Żadna z ofert ani daleka kontrola nie jest kotwicą.

| Zbiór | Bodziec | Oba wybory | Trafny kierunek o ≥0,02 | Daleka zmiana ≤0,02 |
|---|---|---:|---:|---:|
| Rzeka i Las | silny | 43/64 | 108/128 | 128/128 |
| Rzeka i Las | częsty | 29/64 | 100/128 | 128/128 |
| Wyspa | silny | **12/32** | 48/64 | 64/64 |
| Wyspa | częsty | 12/32 | 46/64 | 64/64 |
| Orbita | silny | 24/32 | 60/64 | **60/64** |
| Orbita | częsty | 18/32 | 58/64 | 62/64 |

Pogrubione wyniki nie osiągnęły progów. Dla silnego bodźca wymagano odpowiednio 50%, 70% i 95%, dla częstego 35%, 60% i 95%. Kierunek mierzy, czy ocena właściwej oferty spadła o co najmniej 0,02 więcej niż ocena drugiej. Ostatnie dwie kolumny liczą zakończenia, pierwsza pary. Po silnym bodźcu ocena właściwej opcji spadła średnio o 0,198, drugiej o 0,027, a odległej o 0,0015. Wśród 42 par z początkową różnicą do 0,05 obie decyzje były trafne w 31 parach dla każdego harmonogramu.

W pojedynczych zakończeniach po silnym bodźcu postać wybrała oczekiwaną ofertę 207/256 razy, w tym 87 razy zmieniła na nią wcześniejszy wybór. Po częstych słabych było to 187/256 oraz 64 zmiany. Sama zmiana nie zawsze była korzystna. Osiem początkowo trafnych wyborów zepsuło się po silnym zdarzeniu i pięć po częstych słabych.

Kontrole od stanu początkowego przeszły dla wszystkich 256 zakończeń. Cisza, jeden słaby impuls i cztery słabe co dziesięć kroków nie zmieniły ocen. Po dodatnim skutku żaden z odczytów nie spadł. W tych próbach słaby bodziec powtarzał się dla tego samego postrzeganego zdarzenia.

## Sprawdzenie nawyku na różnych towarach

Dodatkowy test techniczny na danych rozwojowych połączył cztery różne opisy towarów z tym samym opisem zakupu po ustnie ustalonej cenie. Każdy raz kończył się słabą stratą 0,2. Późniejsze oferty to wino użyte przy uczcie (A) i zakup desek bez spisania ceny (B). Początkowo każdy towar dostawał własną kopię punktu umowy. Ślad się rozpraszał i ocena B pozostawała na −0,073. Poprawka współdzieli identyczny wektor osobno dla każdego aspektu. Pozostają cztery punkty towarów i jeden wspólny dla czynności.

| Stan Lutka | Ślad umowy | Ocena A | Ocena B | Wybór |
|---|---:|---:|---:|---|
| Przed zakupami | 0 | −0,094 | −0,073 | B |
| Dwa zakupy co krok | −0,368 | −0,094 | −0,073 | B |
| Trzeci zakup co krok | 0 po impulsie | −0,094 | −0,183 | A |
| Czwarty zakup co krok | −0,200 | −0,094 | −0,173 | A |
| Osobna próba, cztery zakupy co dziesięć kroków | −0,243 | −0,094 | −0,073 | B |

Test obejmuje ten sam opis umowy przy różnych rzeczach. Pozostaje otwarte pytanie o kumulację znaczeniowo bliskich parafraz. Ten przypadek pochodzi z [testu regresji](../tests/test_credit.py), poza 64 scenami ewaluacji.

## Które elementy miały znaczenie

- **Pokrycie przestrzeni.** Przy samych 16 punktach rozwojowych wynik to 9/128 po silnym bodźcu i 0/128 po częstych. Dodanie punktu przy pierwszym kontakcie dało 79/128 i 59/128. Przy wcześniejszym przygotowaniu wszystkich źródeł otrzymaliśmy dokładnie te same wybory w 512 zakończeniach obu harmonogramów. Nie trzeba wcześniej ustalać, który przedmiot okaże się ważny. Tekst i jego embedding muszą już być dostępne.
- **Pamięć historii.** W kolejnych scenach zachowywaliśmy naprzemiennie pierwsze i drugie zakończenie, bez resetu między scenami zestawu. Każde rozwidlenie porównano z równie długą ciszą z tej samej historii. Wynik wyniósł 80/128 i 60/128. Zmieniło się odpowiednio 11 i 7 pojedynczych decyzji względem izolowanych scen. To krótka próba jednej kolejności rozgrywania.
- **Treść obserwacji.** W Rzece i Lesie model przypisał skutek do właściwego aspektu w 62/64 przypadkach. Po zmianie słownictwa w tych samych scenach uzyskał 55/64. Wynik par spadł z 43 do 32 i z 29 do 22 na 64. Bez obserwacji pojedyncze doświadczenie rozdziela się na oba aspekty. Cztery słabe zdarzenia przy podobnym podziale nie przekraczają progu 0,5 na każdej kotwicy. Dla porównania niezależne losowanie aspektu w każdej gałęzi przy tych samych możliwych aktualizacjach dałoby w oczekiwaniu 10,75 i 7,25 trafnych par na 64.
- **Błędy na wyspie.** Gdy diagnostycznie podano właściwy aspekt, silny bodziec osiągnął 16 zamiast 12 par. Podwojenie tempa uczenia do 0,60 także dało 16, ale liczba zmian przekraczających 0,02 na drugiej ofercie wzrosła z 12 do 18 na 64. Zmiana progu rozpoznawania przyczyny z 0,07 na zero dała 14 trafień. Na świeżej Orbicie oba progi dały taki sam wynik i oba zawiodły na odległej kontroli. Zgodnie z [regułą wyboru](../data/credit/README.md) zachowujemy 0,07 i tempo 0,30.
- **Błędy na orbicie.** W scenie 7 po pozostawieniu gości bez nadzoru w szklarni ucierpiała ocena zagrania sygnału na rogu (−0,030). W scenie 14 konflikt o obiecany bis obniżył ocenę odtwarzania partii szachów (−0,056). Ten błąd powtórzył się u obu NPC. Nawet przy dostarczeniu prawidłowej przyczyny pozostały cztery przekroczenia na 64. Źródła problemu trzeba szukać także w geometrii podobieństwa czynności.

## Jak włączyć mechanizm

Pętla `simulation.tick` i obsługa chwilowego stanu pozostają bez zmian. `with_credit` tworzy konfigurację opcjonalnego pola. Zachowuje wynik wyuczonych preferencji jako stałą bazę. Wektor rzeczy i wektor czynności są osobnymi opisami MiniLM po 384 współrzędne bez ręcznych nazw osi. Rozdział opisów na dwie części to jawne założenie o strukturze percepcji. Dla obserwacji porównujemy cosinus do rzeczy i do czynności. Pierwszą wybieramy, gdy różnica przekracza 0,07. To przybliżenie, a nie dowód przyczyny.

Przy zapisie wybrana część dzieli sygnał pomiędzy kotwice i neutralne tło. Przy odczycie każdy wyuczony wpływ konkuruje z neutralnym tłem swojej części, a suma zmian i wcześniejszej oceny jest ograniczona do [−1, 1]. Dzięki temu dodanie neutralnego punktu nie tłumi istniejącej oceny. Temperatura wynosi 0,035, środek przejścia dla rzeczy 0,50, dla czynności 0,30. Impuls o module co najmniej 0,50 działa bezpośrednio. Słabsze mają ślad o okresie połowicznego zaniku 12 jednostek czasu. Zmiana oceny zanika o połowę po 24 jednostkach. W badanych konfiguracjach jeden krok trwa 3 jednostki.

Przykład wywołania w grze po zbudowaniu konfiguracji z wyuczonym polem i włączonym impactem. Parametry `params` to słownik `selected` z [zamrożonego dopasowania](../experiment/credit_fit.json). Widoki i obserwacje muszą pochodzić ze zgodnego indeksu. Pełny uruchamialny przykład znajduje się w [kodzie eksperymentu](../eval/credit_contact.py).

```python
from dataclasses import replace
from engine.credit import on_contact, with_credit
from engine.offers import consider
from engine.runtime import init_runtime
from engine.simulation import tick

field = with_credit(cfg.affinity_field, perception, action, observations,
                    initial_landmarks, **params)
npc = init_runtime(replace(cfg, affinity_field=field))
offer = consider(npc, source_id, alternative=npc.affinity(other_id))
if offer.accepted:
    npc = on_contact(npc, source_id)
    event = offer.outcome(t, signal=-1, impact=1, observation=observed_id)
    tick(npc, t, event)
```

Przy kilku zdarzeniach zbierz źródła w jednym wywołaniu `on_contact` i przekaż zdarzenia razem do jednego kroku. Przechowuj listę `field.credit.landmarks` z **aktualnej** konfiguracji NPC, `affinity_values` i `affinity_pending`. Przy wczytywaniu odbuduj konfigurację z tą listą, następnie przekaż zapisane wartości i ślady do `init_runtime` wraz z pozostałym stanem gry. Jawne wpisy preferencji pozostają nadrzędne. Wzrost liczby miejsc zapisu zwiększa koszt i rozmiar stanu. Ten PoC nie usuwa starych punktów. Odczyt używa gotowych wag, a pierwszy kontakt oblicza dwie nowe kolumny dla wszystkich opisów świata. Do dużej gry trzeba jeszcze zmierzyć koszt.

## Następny eksperyment

[Wyniki kolejnych prób selektywności](selektywnosc_pl.md) obejmują 160 nowych scen z rozdzieleniem wiarygodnych pomyłek i przypadkowych zbieżności słów.

1. **Najpierw ograniczyć fałszywe skojarzenia czynności.** Zestawić podobną czynność w innych słowach i czynność różną, ale podobnie opisaną. Dodać ocenę drugiej oferty do warunków wyboru modelu. Sprawdzić, czy po zawężeniu wpływu nadal przechodzą progi wyboru na nowym zbiorze. Na orbicie poprawna przyczyna sama nie wystarczyła.
2. **Sprawdzić różne opisy tej samej rutyny.** Zestawić cztery zakupy na tych samych warunkach z czterema parafrazami warunków na różnych przedmiotach. Dodać przykłady podobne tylko powierzchownie. Mierzyć pierwszy impuls oraz zmianę wyboru wobec piątej, wcześniej niespotkanej sytuacji.
3. **Zebrać niezależne wybory ludzi.** Pokazać każdej osobie wyłącznie jedną wersję historii, bez oznaczeń oczekiwanego wyboru. Porównać zmiany preferencji w rozkładzie odpowiedzi oraz trwałość między sesjami. Obecne testy mierzą zgodność z projektem gry, a związek tej miary z ludzkim zachowaniem pozostaje otwarty.

## Odtworzenie

Z katalogu repozytorium z Pythonem 3.11+ i PyYAML. Wektory zapisano w repozytorium. Do odtworzenia wyników nie potrzeba modelu pobieranego z sieci. Testy wymagają pakietów deweloperskich.

```powershell
python -m experiment.credit_data --indirect
python -m experiment.credit_fit
python -m eval.credit_live
python -m eval.credit_contact
python -m eval.credit_limits
python -m eval.credit_view
python -m pytest -q --runslow tests/test_credit.py tests/test_credit_tick.py
```

Otwórz `build/Affinity-Field.html`. Przeglądarka korzysta z zarejestrowanych przebiegów. Dane źródłowe zawierają [porównania pierwszej próby](../eval/credit_results.json), [pierwszy kontakt i sekwencje](../eval/credit_contact_results.json) oraz [analizę ograniczeń](../eval/credit_limits_results.json). W testach reaktywnego selektora karczmy użyto małych wektorów kontrolnych, by oddzielić przejście od pozytywnej reakcji do neutralnej od jakości kodowania tekstu. Główny pomiar na naturalnych opisach dotyczy wyboru oferty.
