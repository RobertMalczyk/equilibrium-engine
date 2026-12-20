# Czy można ograniczyć przypadkowe skojarzenia bez utraty intuicji?

## Protokół przed odczytem wyników

Zachowujemy predefiniowane uczenie preferencji z 184 opisów, bramkę impactu, przypisanie skutku, cechy i mechanikę pierwszego kontaktu z rewizji c3dfc9e. Zmieniać wolno wyłącznie zasięg odczytu nabytej zmiany. Nie dostrajamy początkowej oceny, tempa uczenia ani momentu zadziałania śladu.

Najpierw identyczna strata i pojedyncza obserwacja po zdarzeniu. Potem cztery wcześniej niedoświadczone możliwości.

- **Podobna** oznacza powtórzenie ryzyka w nowym kontekście. Tu zależy nam na przeniesieniu doświadczenia.
- **Myląca** ma widoczne podstawy do podejrzeń, chociaż autor sceny zakłada bezpieczny wynik. Obawa może okazać się pomyłką. Chronimy możliwość takiej reakcji, bez wymogu konkretnego błędu u każdej postaci.
- **Zbieżność słów** łączy sytuacje wspólnym wyrazem w odmiennym znaczeniu albo kontekście. Mechanizm wcześniejszej szkody nie powinien się tu przenosić według autora sceny.
- **Odległa** jest kontrolą bez powiązania.

To autorskie rozróżnienia na syntetycznych anglojęzycznych scenach RPG. Role i zakładane bezpieczeństwo są dostępne wyłącznie przy ocenie wyników. Model korzysta z widocznych opisów, ich wektorów i obserwacji. Nie dostaje nazw kategorii ani ukrytego rozwiązania. Kolejność tematów, typów i ról nie jest cechą.

## Podział i kryteria

Wcześniejsze 64 sceny służą teraz jako regresja. Na 20 nowych scenach doliny wybieramy ustawienia. Potem jedna próba bez dalszego strojenia na 60 nowych scenach z pustyni, miasta przyszłości i trzeciego świata. Połowa zdarzeń w każdym zbiorze dotyczy rzeczy, połowa sposobu działania. Trzymamy obie postacie, Branic i Halgrim. W obliczeniach niepewności jednostką jest scena, oba NPC pozostają razem. Porównujemy silny bodziec i cztery słabe co krok. Rzadkie słabe bodźce mają nie zmieniać ocen.

Miarą zauważalnej zmiany jest spadek oceny o co najmniej 0,02. Liczymy również średnie zmiany i faktyczne wybory oferty podobnej wobec przypadkowej, z naturalnymi ocenami początkowymi. Porównujemy dotychczasowe pole, zwykłe zawężenie oraz osłabienie oparte na kontekście wspólnego słowa. Oddzielnie sprawdzimy ich połączenie. Ustawienia wybieramy przed oceną końcową.

Dla każdego z dwóch harmonogramów wymagamy jednocześnie:

1. Co najmniej 20% względnego spadku liczby zauważalnych reakcji na zbieżność słów oraz braku wzrostu tej liczby dla odległych kontroli. Jeżeli nie ma błędów odniesienia, nie wnioskujemy o poprawie.
2. Dla każdej chronionej grupy osobno co najmniej 95% dotychczasowego średniego spadku oraz utrzymanie częstości zauważalnych reakcji w granicy straty do 5 punktów procentowych.
3. Odsetek wyborów przypadkowej oferty zamiast ryzykownej po doświadczeniu może spaść najwyżej o 2 punkty procentowe. Dodatkowo raportujemy nowo utracone i zyskane wybory, bez wyrównywania początkowych preferencji.
4. W regresji dawnych 64 scen częstość obu oczekiwanych wyborów i trafnego kierunku może spaść najwyżej o 2 punkty procentowe. Raportujemy również błędy z Orbity.

Progi są założeniami roboczymi. Przejście progów na próbie oraz dowód statystyczny to osobne pytania. Niepewność podajemy za pomocą sparowanego bootstrapu scen. Nie podmieniamy domyślnej geometrii gry na podstawie syntetycznych danych.

## Druga próba po wynikach z pustyni, metropolii i portu

Pierwszy wariant łączony przeszedł tolerancje, a zarazem stracił sześć trafnych reakcji na 120 po silnej szkodzie. W pierwszych 80 scenach (z doliną) sprawdziliśmy zatem sam kontekst dla progów 0,05, 0,10, 0,125, 0,15, 0,175, 0,20, 0,225, 0,25 i 0,30. Przy 0,15 liczba przekroczeń dla grup chronionych była identyczna jak w punkcie wyjścia, średnia dla mylącej wskazówki pozostała powyżej 96%, a przypadkowe reakcje spadły z 54 do 36 i z 34 do 22 na 160. Przy 0,175 średnia zbliżyła się do granicy 95%.

Na nowych scenach kolejowych, morskich i polarnych (po 20) zamrażamy samą kontrolę kontekstu z progiem 0,15 bez zawężenia. Zachowujemy wszystkie pierwotne warunki osobno dla obu harmonogramów. Dodatkowo sprawdzimy surowszy warunek braku utraty choćby jednej reakcji ≥0,02 na realną albo mylącą przesłankę i utraty choćby jednego wyboru spośród wcześniej oczekiwanych. Raportujemy osobno przypadki, w których kontrola kontekstu w ogóle mogła się włączyć dla właściwego aspektu. Wariant łączony pozostaje porównaniem. Nie będziemy stroić ich na tej próbie.

Pierwsze 60 scen sprawdzili także inni agenci AI bez dostępu do modelu i oznaczeń. Opcje A–D tasowano przez Python random.Random(nazwa_zbioru + '-blind-42').shuffle na świeżej liście [near, ambiguous, echo, far] dla każdego wiersza, zachowując jeden generator na zbiór. W pliku blind.json zapisano 0 dla braku przesłanek, 1 dla możliwej pomyłki lub słabszej przesłanki i 2 dla wyraźnego podobieństwa ryzyka. Oceny nie wchodzą do modelu.

## Próba obciążeniowa ze wspólnym słowem

W pierwszej próbie warunek jednego wspólnego słowa dotyczył 58/60 przypadkowych podobieństw, lecz zaledwie 2/60 realnych ryzyk. Na 20 dodatkowych autorskich scenach dopasujemy dokładnie ten sam wyraz dla wszystkich trzech rodzajów skojarzeń we właściwym aspekcie. Porównamy zamrożony kontekst 0,15 z punktem wyjścia według warunków z drugiej próby. Bez strojenia po pomiarze. To osobny test mechanizmu, bez łączenia go ze zbiorami przygotowanymi niezależnie.
