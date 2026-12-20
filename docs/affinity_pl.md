# Affinity field w trakcie gry

## Uruchomienie

Otwórz [Affinity-Demo.cmd](../Affinity-Demo.cmd) albo uruchom w katalogu projektu
`python -m eval.affinity_demo --open`. Potrzebujesz Pythona 3.11 lub nowszego i pakietu PyYAML.
Serwer działa lokalnie pod adresem wyświetlanym w konsoli. Ctrl+C kończy jego pracę.

1. Zostaw zaznaczony gulasz grzybowy. Dwa razy wybierz **Kiepską**.
2. Przełącz widok na **Mapa pola**. Wskaż dowolny punkt trójkąta. Kolor pokazuje
   aktualne nastawienie Lutka, a dwie liczby pokazują ocenę przed grą i teraz.
   Silnik oblicza 325 próbek. W pamięci NPC wystarczą trzy zmienne dla smaków.
3. Sprawdź **Gdyby dostał zupę…**. To dwie niezależne próby przy tym samym stanie
   początkowym Lutka. Jedyna różnica to pamięć smaków. Próba nie zapisuje posiłku.
4. Wybierz **Poczekaj**. Odchylenie od początkowych preferencji zmaleje o połowę.
   Podaj dobrą porcję. Sprawdź, czy Lutek znowu ciepło zareaguje na zupę.

W widoku historii jeden krok odpowiada jednej decyzji gracza. Porcja zajmuje jeden
krok silnika, a oczekiwanie dziesięć. Cofanie odtwarza historię od początku.
Odświeżenie strony zaczyna nową rozgrywkę.

## Co pokazała próba

Wartości z `python -m eval.affinity_demo --report`, zaokrąglone do czterech miejsc.

| Upodobanie | Na początku | Po jednym kiepskim gulaszu | Po dwóch |
|---|---:|---:|---:|
| Gulasz | +0,2185 | −0,3364 | −0,6083 |
| Zupa grzybowa | +0,1684 | −0,2363 | −0,4345 |
| Chleb | +0,4381 | +0,4380 | +0,4380 |

Lutek na pierwszą porcję reaguje ciepło. Skutek poznaje po jej podaniu.
Na niepróbowaną zupę po dwóch porcjach gulaszu reaguje neutralnie.
W równoległej próbie bez uczenia nadal odpowiada ciepło.
Gulasz i zupa mają wspólny składnik. Ocena chleba zmieniła się o mniej niż 0,0001.
Odległy wpływ może być bardzo mały, bo każdy punkt ma ciągłą wagę podobieństwa.

## Ludzie

Uruchom `python -m eval.affinity_demo --people`. Bruno obraża Lutka. W następnym
kroku Aleks udziela mu pomocy. W [konfiguracji](../data/affinity/people.yaml) Bruno
i Aleks są blisko siebie, a Iga leży w innym obszarze pola.

| Zaufanie Lutka do Aleksa | Z uczeniem | Bez uczenia |
|---|---:|---:|
| Przewidywane przed zdarzeniami | 0,5762 | 0,5762 |
| Pierwsze wrażenie po zniewadze Bruna | 0,4100 | 0,5762 |
| Indywidualna relacja po pomocy Aleksa | 0,6354 | 0,8857 |

Wpływ na urazę wobec Igi wyniósł około 0,000034. Po spotkaniu Aleks ma już własną
historię relacji. Parametr `prior_weight` pozwala utrzymać wpływ grupy na wartość,
do której ta relacja powoli wraca. Domyślne zero pozostawia tylko pierwsze wrażenie.

## Co zmieniło się w silniku

W wersji `main` odczyt preferencji posiłku korzystał z ręcznej tabeli.
Gałąź `affinity-field` dodała odczyt przez podobieństwo kosinusowe, lecz wartości
punktów odniesienia pozostawały stałe. Prototypy karczmy korzystały też z ręcznych
ocen aktywności i historii powtórzeń. Wspólna pamięć dla podobnych obiektów
wymagała połączenia odczytu z wynikiem zdarzenia w pętli symulacji.

- Każdy NPC przechowuje własne wartości punktów odniesienia. Położenie obiektów
  i osób pozostaje stałe. Obiekty i osoby mają osobne przestrzenie i używają tej
  samej funkcji podobieństwa.
- Gra może przekazać wynik w `context.affinity_experience` albo ustawić
  `learning.outcomes` dla typów zdarzeń. [Scenariusz zatrucia](../data/affinity/delayed.yaml)
  pokazuje, jak przypisać późniejszy efekt do wcześniejszego posiłku.
- Pamięć czyta surowe zdarzenia. Wybór reakcji, nastrój i wcześniejsze uprzedzenia
  nie zwiększają siły dowodu. Ręczne wpisy `affinities` mają pierwszeństwo.
- Silnik czyta poprzedni stan pola przez cały krok, a potem zapisuje wszystkie skutki
  razem. Ten sam stan początkowy i historia odtwarzają wynik. Dane wystarczające
  do przeniesienia samych preferencji to `affinity_values` i `people_values`.

## Granice PoC

Współrzędne w obu demonstracjach są ręczne. Liczby celowo uwidaczniają efekt po
kilku krokach. W szczególności okres połowicznego zaniku dla posiłków wynosi tylko
30 sekund symulacji. Te wartości wymagają kalibracji dla rytmu konkretnej gry.
W przypadku ludzi to samo zdarzenie może zmienić relację osobistą i ocenę grupy.
Warto stroić siłę tych zmian oddzielnie. Brak współrzędnych oznacza brak uogólnienia.
Gra odpowiada za wskazanie przyczyny skutku.

[Opis API i równań](live_affinity.md) zawiera działający przykład ze scenariuszem.
[Generator offline](affinity_build.md) buduje pole obiektów z lokalnych ocen.
Wbudowany zbiór testowy 76 obiektów jest przykładem ręcznym. Test 22 par wykrywa
regresje obliczeń. Nie mierzy skuteczności modelu językowego na nowej treści.
