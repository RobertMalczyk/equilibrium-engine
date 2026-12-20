# Affinity field w trakcie gry

## Uruchomienie

Otwórz [Affinity-Demo.cmd](../Affinity-Demo.cmd) albo uruchom w katalogu projektu
`python -m eval.affinity_demo --open`. Potrzebujesz Pythona 3.11 lub nowszego i pakietu PyYAML.
Serwer działa lokalnie pod adresem wyświetlanym w konsoli. Ctrl+C kończy jego pracę.

[Affinity-Calibrated.cmd](../Affinity-Calibrated.cmd) uruchamia osobny wariant
skalibrowany na [historiach syntetycznych](trajectories_pl.md). Liczby i kroki poniżej
dotyczą wariantu domyślnego.

1. Zostaw zaznaczony gulasz grzybowy. Dwa razy wybierz **Kiepską**.
2. W zakładce **Sąsiedzi** porównaj podobieństwo opisów i zmiany ocen. Wybierz
   **Pokaż wszystkie**, żeby przeszukać pozostałe 85 obiektów. Zmiana zaznaczonego
   dania pozwala sprawdzić inne sąsiedztwo bez podawania posiłku.
3. Sprawdź **Gdyby dostał zupę…**. To dwie niezależne próby przy tym samym stanie
   początkowym Lutka. Jedyna różnica to pamięć smaków. Próba nie zapisuje posiłku.
4. Wybierz **Poczekaj**. Odchylenie od początkowych preferencji zmaleje o połowę.
   Podaj dobrą porcję. Sprawdź, czy Lutek znowu ciepło zareaguje na zupę.

W widoku historii jeden krok odpowiada jednej decyzji gracza. Porcja zajmuje jeden
krok silnika, a oczekiwanie dziesięć. Cofanie odtwarza historię od początku.
Odświeżenie strony zaczyna nową rozgrywkę.

## Skąd pochodzi przestrzeń

[Katalog świata](../data/affinity/world.yaml) zawiera angielskie opisy 86 obiektów,
8 osób, 13 wspomnień i 4 wcześniejszych spotkań. Lokalny model `all-MiniLM-L6-v2`
zamienia każdy opis na wektor 384 liczb. Wymiary nie mają przypisanych nazw.
Do modelu trafia wyłącznie tekst opisu. Polskie nazwy służą do wyświetlania.

[Indeks 111 wektorów](../data/affinity/world.minilm.json) jest dołączony do gry.
Przed pierwszym krokiem symulacji silnik wylicza wagi podobieństwa i początkowe
oceny obiektów. Pamięć Lutka zaczyna z ocenami wcześniejszych doświadczeń
z [profilu](../data/affinity/inn.yaml). Inny NPC może mieć inne oceny, korzystając
z dokładnie tego samego indeksu. Nowy opis wymaga przebudowy indeksu poza grą.

Lista sąsiadów porównuje bezpośrednio dwa opisy. Siła przeniesienia doświadczenia
zależy od tego, jak silnie obydwa opisy odwołują się do tych samych wspomnień.
Dlatego ocena zupy może zmienić się bardziej niż ocena gulaszu.

## Co pokazała próba

Wartości z `python -m eval.affinity_demo --report`, zaokrąglone do czterech miejsc.

| Upodobanie | Na początku | Po jednym kiepskim gulaszu | Po dwóch |
|---|---:|---:|---:|
| Gulasz | +0,2122 | −0,2995 | −0,5594 |
| Zupa grzybowa | +0,2197 | −0,3131 | −0,5835 |
| Chleb | +0,4473 | +0,4470 | +0,4468 |

Lutek na pierwszą porcję reaguje ciepło. Skutek poznaje po jej podaniu.
Na niepróbowaną zupę po dwóch porcjach gulaszu reaguje neutralnie.
W równoległej próbie bez uczenia nadal odpowiada ciepło.
Podobieństwo kosinusowe gulaszu do zupy wynosi 0,550, a do chleba 0,283.
Ocena chleba zmieniła się o mniej niż 0,0005. W osobnej próbie zamiana samych
opisów zupy i chleba przed wygenerowaniem wektorów przeniosła efekt na ID chleba.

## Ludzie

Uruchom `python -m eval.affinity_demo --people`. Bruno obraża Lutka. W następnym
kroku Aleks udziela mu pomocy. Model umieścił Bruna najbliżej Aleksa na podstawie
opisów ich zajęć. [Profil](../data/affinity/people.yaml) ustala, jak Lutek wspomina
wcześniejsze spotkania.

| Zaufanie Lutka do Aleksa | Z uczeniem | Bez uczenia |
|---|---:|---:|
| Przewidywane przed zdarzeniami | 0,5967 | 0,5967 |
| Pierwsze wrażenie po zniewadze Bruna | 0,4297 | 0,5967 |
| Indywidualna relacja po pomocy Aleksa | 0,6570 | 0,9083 |

Wpływ na urazę wobec Igi wyniósł około 0,000053. Po spotkaniu Aleks ma już własną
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

Ręcznie ustalone oceny wspomnień i parametry uczenia uwidaczniają efekt po
kilku krokach. W szczególności okres połowicznego zaniku dla posiłków wynosi tylko
30 sekund symulacji. Te wartości wymagają kalibracji dla rytmu konkretnej gry.
W przypadku ludzi to samo zdarzenie może zmienić relację osobistą i ocenę grupy.
Warto stroić siłę tych zmian oddzielnie. Brak współrzędnych oznacza brak uogólnienia.
Gra odpowiada za wskazanie przyczyny skutku.

[Opis API i równań](live_affinity.md) zawiera działający przykład ze scenariuszem.
[Generator offline](affinity_build.md) buduje indeks z opisów. Na 22 parach
z [wcześniejszego eksperymentu](../experiment/affinity_entities.yaml) początkowe
oceny Lutka miały zgodny ze wzorcem znak po obu stronach w 11 parach. To proste
porównanie profilu z ocenami autora, osobne od wcześniejszego testu na czterech
jawnych osiach. Semantyczna bliskość pojęć nie przesądza o tym, czy postać
powinna oceniać je podobnie.
