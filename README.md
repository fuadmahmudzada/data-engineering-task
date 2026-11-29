Qeyd: Readme dən çox taskı necə etdiyimi izah etməyə çalışdım. Task azərbaycanca olduğundan bunu da azərbaycanca saxladım
# Kitab mağazası satış məlumatları

Üç CSV faylını təmizləyib PostgreSQL-ə yükləyən Python skripti (`load_data.py`) və 5 SQL sorğusu var. Bu data engineering mentorshipə qəbul almaq üçün edilən test tapşırığıdır.

## Necə işə salmaq olar?

Lazım olanlar: Git, Docker Desktop (Docker engine-in işlək vəziyyətdə olduğundan əmin olun) və Python. Python 3.11.1 ilə işlətmişəm, əmrləri Windows PowerShell-də yoxlamışam.

```
git clone <repo-url>
cd <repo-qovluğu>
docker compose up -d
docker compose ps
```

`docker compose ps` əmrində `db` konteyneri `healthy` olana qədər 10-15 saniyə gözləyirik. Sonra:

```
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
python load_data.py
```

Skript əvvəlcə `sql/schema.sql` faylını icra edir (`CREATE TABLE IF NOT EXISTS`), cədvəlləri manual yaratmaq lazım deyil. Sorğuları belə işlədirəm:

```
Get-Content sql\q1_monthly_revenue.sql | docker compose exec -T db psql -U postgres -d bookstore
```

5432 portu artıq başqa PostgreSQL servisi tərəfindən tutulmuş ola bilər. Mənim kompüterimdə belə oldu və skript "password authentication failed" xətası verdi. O halda root qovluqda `.env` faylına `DB_PORT=5433` yazıb `docker compose up -d` əmrini təkrar edirəm, skripti işlətməzdən əvvəl isə terminalda `$env:DB_PORT="5433"` verirəm. Skript bağlantı ayarlarını `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` mühit dəyişənlərindən oxuyur.

Bazanı sıfırdan başlatmaq üçün `docker compose down -v` yazıram.

Skripti iki dəfə ardıcıl işlətdim. Təzə bazada ilk işə salmanın output-u:

```
customers: read 326, dropped 6, loaded 320
  dropped 6: duplicate customer_id
  customer_id unique: yes
products: read 60, dropped 0, loaded 60
  product_id unique: yes
orders: read 2425, dropped 112, loaded 2313
  dropped 44: blank customer_id
  dropped 25: unknown product
  dropped 25: duplicate order_id
  dropped 18: quantity <= 0
  order_id unique: yes
checks after load
  dim_customer: 320 rows in db, same as loaded, ok
  dim_product: 60 rows in db, same as loaded, ok
  fact_orders: 2313 rows in db, same as loaded, ok
  revenue: total 44372.80, sum of months 44372.80, ok
```

İkinci işə salmada da eyni sətirlər çıxdı. İki işə salmadan sonra cədvəllərdəki sətirləri bazadan ayrıca saydım:

```
  c  | p  |  o   
-----+----+------
 320 | 60 | 2313
(1 row)
```
Hər şeyi bir əmrlə Docker-də işlətmək də olur (bonus hissə):

```
docker compose up --build -d
docker compose logs pipeline
docker compose ps -a
```

`pipeline`  `db` healthy olana qədər gözləyir, skripti bir dəfə işlədir və çıxır. `docker compose ps -a` çıxışında pipeline `Exited (0)`, db isə `healthy` göründü, loglarda yuxarıdakı eyni sətirlər çıxdı. Konteyner bazaya `db:5432` ünvanı ilə qoşulur, ona görə `.env`-dəki `DB_PORT` ona təsir etmir. `data/` qovluğu yalnız oxumaq üçün qoşulur, atılan sətirlər isə `rejected/` qovluğuna yazılır və kompüterimdə görünür. `docker compose run --rm pipeline` ilə təkrar işlətdim, bazadakı sayılar yenə 320, 60 və 2313 oldu.

## Məlumat problemləri və qərarlarım

Skript hər fayl üçün oxunan, atılan (səbəbi ilə) və yüklənən sətir sayını çıxarır. Atılan sətirlər səbəb sütunu ilə `rejected/` qovluğuna CSV kimi yazılır, bu qovluq git-də yoxdur və hər işə salmada yenidən yazılır. Bir sətirdə bir neçə problem olsa, yalnız birincisi sayılır.

customers.csv: 326 sətir oxunub, 6-sı atılıb, 320-si yüklənib. 6 müştərinin ID-si iki dəfə təkrarlanır (məsələn, C0038, C0100, C0285). İki sətir eynidir, yalnız birində ad tam böyük hərflə yazılıb ("ELNUR HƏSƏNLI" və "Elnur Həsənli"). Dublikat dedikdə eyni customer_id-ni nəzərdə tuturam, adı tam böyük hərfli olan sətri atıram. Birinci sətri saxlamaq təsadüfi seçim olardı, çünki böyük hərfli sətir bəzən birinci, bəzən ikinci gəlir.

customers.csv, şəhər: eyni şəhər müxtəlif cür yazılıb: " Bakı" (əvvəlində boşluq), "baku " (sonunda boşluq), "BAKU", "Baki", "SUMGAIT", "GANJA", "Sheki", "Lenkeran". Hamısını 5 standart şəhər adına uyğunlaşdırdım: Bakı, Sumqayıt, Gəncə, Şəki, Lənkəran. Bunu əvvəlcədən təyin edilmiş sabit lüğətlə edirəm. Lüğətdə olmayan yazılış gəlsə, skript xəta ilə dayanır, özündən uyğunlaşdırma aparmır.

customers.csv, tarix: signup_date üç formatdadır: `2024-07-04`, `19.06.2025`, `14/03/2025`. Nöqtəli və `/` ilə yazılan formatlarda gün əvvəldədir: bəzi tarixlərdə birinci hissə 12-dən böyükdür. Hamısını DATE-ə çevirdim.

customers.csv, e-poçt: bəzi müştərilərin e-poçtu boşdur (məsələn C0110). NULL-ı saxladım, uydurma dəyər yazmadım. Heç bir sorğu e-poçtdan istifadə etmir. Dolu olanlar düzgün formadadır, toxunmadım.

products.csv: 60 sətir oxunub, heç biri atılmayıb. Kateqoriyalar müxtəlif yazılıb: "biznes " (sonunda boşluq), "TARIX", "usaq kitablari", "BƏDİİ" (bədii ədəbiyyatın qısaldılmış forması). Lüğətlə 5 kateqoriyaya uyğunlaşdırdım: Biznes, Tarix, Uşaq kitabları, Texnologiya, Bədii ədəbiyyat. Burada çətin qərar "IT" ilə bağlıdır. Bu söz həmişə eyni cür "IT" yazılıb, digər kateqoriyaların isə 2-3 yazılışı var, ona görə IT-ni Texnologiya kateqoriyasının başqa adı saydım. Əmin deyiləm, ayrıca kateqoriya da ola bilər. Bu seçim Q5 nəticəsinə təsir edə bilər.

products.csv, qiymət: qiymət mətn kimi gəlir və üç formada yazılıb: `6.00`, `25,00` (vergüllü), `22 AZN`. " AZN" hissəsini silirəm, vergülü nöqtəyə çevirirəm, NUMERIC(10,2) kimi saxlayıram. İki kitabın (P001, P045) qiyməti boşdur, ona görə NULL saxladım. Sifariş sətirlərinin öz qiyməti var, ona görə gəlir hesabına təsir etmir.

orders_2026_08_10.csv: 2425 sətir oxunub, 112-si atılıb, 2313-ü yüklənib.

25 sətir dublikat order_id-dir (məsələn O000048). Bütün sütunlar eynidir, birini saxlayıram.

18 sətirdə quantity mənfidir (məsələn O001295, quantity -1). Atdım. Mənfi işarənin səhv yazılma, yoxsa qaytarma olduğunu bilmirəm, qaytarma isə artıq statusda (refunded) görünür.

25 sətir cədvəldə olmayan P999 məhsuluna aiddir (məsələn O001592). Atdım, çünki xarici açar real məhsul tələb edir.

44 sətirdə customer_id boşdur (məsələn O001407). Atdım. Bu çətin qərar idi. Onları "qonaq sifarişi" kimi müştərisiz saxlamaq da olardı, amma onda Q3-dəki şəhər gəlirlərinin cəmi Q1-dəki ümumi gəlirə bərabər olmazdı. Atılan sətirlər `rejected/orders.csv` faylındadır, ona görə heç bir məlumat izsiz itmir.

orders_2026_08_10.csv, vaxt və status: order_ts üç formatdadır: `2026-10-28T03:29:40`, `2026-10-05 15:13:51`, `05.10.2026 22:15` (saniyəsiz). Hər format üçün ayrıca qayda yazıb hamısını TIMESTAMP-a çevirdim. Status "completed", "Completed" və "COMPLETED" kimi yazılıb, kiçik hərfə çevirdim. Statuslar completed, cancelled və refunded-dir, refunded-i PDF-dəki "geri qaytarılmış" sayıram.

Qalan sətirlərdə qiymət (unit_price) products cədvəlindəki qiymətlə üst-üstə düşür (yoxladım), amma iki məhsulun qiyməti boşdur, ona görə gəliri sifariş sətrindəki qiymətdən hesablayıram.

orders_2026_11_01.csv bonus tapşırıq üçündür, ona toxunmamışam.

## Model

Üç cədvəl var: fakt cədvəli `fact_orders` və iki ölçü cədvəli `dim_customer`, `dim_product`.

dim_customer: customer_id (açar), full_name, city, signup_date, email. dim_product: product_id (açar), title, category, price. fact_orders: order_id (açar), order_ts, customer_id, product_id, quantity, unit_price, amount, status. Faktdan hər iki ölçüyə xarici açar var.

Faktın qranulyarlığı bir sifariş, bir sətirdir: təmizləmədən sonra order_id təkrarlanmır. amount yüklənərkən quantity * unit_price kimi hesablanır, beləliklə bütün sorğular eyni rəqəmi cəmləyir. Açarlar mənbə fayllardakı id-lərdir. Surrogate açar məlumatın tarixçəsini saxlamaq üçün lazımdır, mən tarixçə saxlamıram. Tarix ölçü cədvəli qurmadım: Q1 sorğusu ay dəyərini birbaşa order_ts sütunundan götürür və tarix cədvəlinin olması bu 5 sorğunun heç birinə əlavə üstünlük verməzdi.

Təkrar işə salma `INSERT ... ON CONFLICT (açar) DO UPDATE` ilə həll olunub (upsert). Açar eyni olanda sətir yenilənir, yenisi əlavə olunmur.

## SQL sualları

Gəlir qərarım: gəlir yalnız statusu completed olan sifarişlərdən hesablanır. Ləğv olunmuş (cancelled) və geri qaytarılmış (refunded) sifarişlər gəlirə daxil deyil, çünki cancelled sifarişin pulu heç gəlməyib, refunded sifarişin pulu geri qaytarılıb. Gəlir sifariş sətrindəki quantity * unit_price-dır, endirim sütunu yoxdur. Hər sifarişin bir statusu olur, ona görə refunded sifarişləri completed-dən ayrıca çıxmıram, onlar onsuz da completed deyil. Beş sorğunun hamısında eyni `status = 'completed'` filtri var. Sifariş və müştəri sayı da yalnız bu sifarişlər əsasında hesablanır.

Q1, `sql/q1_monthly_revenue.sql`: hər ay üzrə gəlir və sifariş sayı.

```
  month  | revenue  | orders 
---------+----------+--------
 2026-08 | 15136.80 |    637
 2026-09 | 14396.40 |    595
 2026-10 | 14839.60 |    658
(3 rows)
```

Ay `TO_CHAR(order_ts, 'YYYY-MM')` ilə alınır. Üç ayın cəmi 44372.80-dir, skriptin sonundakı yoxlama bunu fakt cədvəlindəki ümumi gəlirlə müqayisə edir.

Q2, `sql/q2_top5_books.sql`: gəlirə görə ən çox satılan 5 kitab.

```
 product_id |  title   |  category   | revenue 
------------+----------+-------------+---------
 P038       | Kitab 38 | Tarix       | 2100.00
 P022       | Kitab 22 | Texnologiya | 1680.00
 P007       | Kitab 7  | Biznes      | 1505.00
 P006       | Kitab 6  | Biznes      | 1345.50
 P053       | Kitab 53 | Tarix       | 1315.60
(5 rows)
```

`ORDER BY revenue DESC, product_id LIMIT 5`. Bərabərlik olsa product_id ilə sıralanır, nəticə hər dəfə eyni çıxır.

Q3, `sql/q3_city_revenue_customers.sql`: hər şəhər üzrə gəlir və müştəri sayı.

```
   city   | revenue  | customers 
----------+----------+-----------
 Bakı     | 25098.40 |       181
 Gəncə    |  7404.40 |        55
 Sumqayıt |  6885.00 |        51
 Şəki     |  3358.20 |        21
 Lənkəran |  1626.80 |        11
(5 rows)
```

Müştəri sayı: ən azı bir completed sifarişi olan müştərilər (gəlirlə eyni baza). Şəhərdə qeydiyyatlı bütün müştərilər kimi də başa düşülə bilərdi, amma bu variantda sorğu sadə JOIN və GROUP BY ilə qalır. Beş şəhərin cəmi 319-dur, Q4-dəki müştəri sayına bərabərdir.

Q4, `sql/q4_repeat_customers_pct.sql`: müştərilərin neçə faizi 1-dən çox sifariş verib.

```
 customers | repeat_customers | repeat_percent 
-----------+------------------+----------------
       319 |              315 |          98.75
(1 row)
```

Məxrəc: ən azı bir completed sifarişi olan 319 müştəri (bazada 320 müştəri var, biri heç completed sifariş verməyib). Sayılan sifarişlər də yalnız completed olanlardır. Bütün 320 müştəriyə bölsəm faiz bir qədər fərqli çıxardı. İkisi də mümkün yanaşmadır, birinciyə üstünlük verdim, çünki bu, alıcılar arasında təkrar alış faizidir.

Q5, `sql/q5_top_book_per_category.sql`: hər kateqoriyada gəlirə görə 1-ci yerdə olan kitab.

```
    category     | product_id |  title   | revenue 
-----------------+------------+----------+---------
 Bədii ədəbiyyat | P029       | Kitab 29 | 1210.00
 Biznes          | P007       | Kitab 7  | 1505.00
 Tarix           | P038       | Kitab 38 | 2100.00
 Texnologiya     | P022       | Kitab 22 | 1680.00
 Uşaq kitabları  | P003       | Kitab 3  | 1144.00
(5 rows)
```

`RANK() OVER (PARTITION BY category ORDER BY revenue DESC)` işlədirəm və rank 1 olanları götürürəm. Bərabərlik olsa iki kitab da görünərdi, ROW_NUMBER birini təsadüfən gizlədərdi. Bu datada hər kateqoriyadan bir sətir çıxdı, yəni bərabərlik yoxdur.

## Daha çox vaxtım olsaydı

Upsert heç nə silmir. Mənbə faylından çıxan və ya təmizləmə qaydası dəyişdiyi üçün artıq yüklənməməli olan sətir bazada qalar. Skript sonda sətir sayını müqayisə edib MISMATCH yazır, amma özü düzəltmir.

Atılan sətirlər yalnız `rejected/` qovluğunda CSV faylı şəklində saxlanılır. Onları bazada ayrıca cədvəldə saxlasaydım, SQL ilə baxmaq asan olardı.

Şəhər və kateqoriya lüğətləri əllə yazılıb. Yeni yazılış gələndə skript xəta ilə dayanır və lüğəti əllə yeniləmək lazımdır. IT kateqoriyası ilə bağlı qərarımı da biznes tərəfdən təsdiqləmək lazımdır.

`status = 'completed'` filtri 5 sorğu faylının hamısında təkrar yazılıb. Qayda dəyişsə, 5 faylı dəyişmək lazımdır. View istifadə etməmişəm.

## Incremental load (bonus)

`orders_2026_11_01.csv` faylında 68 sətir var: 60 yeni və 8 mövcud sifariş. Mövcud 8 sifarişdə yalnız `status` dəyişib (`completed` əvəzinə `refunded` olub); tarix, müştəri, məhsul, miqdar və qiymət eyni qalıb. Yeni sətirlərin birində `customer_id` boş olduğu üçün əvvəlki qaydalarla drop edilir.

Faylı mövcud datanın üzərinə yükləmək üçün skript bu şəkildə işə salınır:

```
python load_data.py orders_2026_11_01.csv
```

Fayl adı ötürülmədikdə skript əvvəlki kimi yalnız `orders_2026_08_10.csv` faylını yükləyir. Yükləmə eyni `upsert` məntiqi ilə işləyir: `order_id` bazada mövcuddursa, sətir (o cümlədən `status`) yenilənir, yoxdursa yeni sətir kimi əlavə olunur. Yeni sətirlər əvvəlki data cleaning qaydalarından keçir, drop edilən sətir isə `rejected/orders_2026_11_01.csv` faylına yazılır. Skript bazaya yazmazdan əvvəl mövcud sifarişlərlə müqayisə apararaq neçə sətrin yeni olduğunu, neçəsinin isə statusunun dəyişdiyini hesablayıb göstərir. Core fayl (`orders_2026_08_10.csv`) artıq bazada olduğu halda bu fayl yüklənəndən sonrakı output:

```
customers: read 326, dropped 6, loaded 320
  dropped 6: duplicate customer_id
  customer_id unique: yes
products: read 60, dropped 0, loaded 60
  product_id unique: yes
orders_2026_11_01: read 68, dropped 1, loaded 67
  dropped 1: blank customer_id
  order_id unique: yes
  new 59, status changed 8, unchanged 0
checks after load
  dim_customer: 320 rows in db, same as loaded, ok
  dim_product: 60 rows in db, same as loaded, ok
  fact_orders: 2372 rows in db, same as before + new, ok
  revenue: total 45171.40, sum of months 45171.40, ok
```

Eyni faylı ikinci dəfə yüklədikdə `new 0, status changed 0, unchanged 67` nəticəsi alındı və bazada yenə 320, 60 və 2372 sətir qaldı. Yükləmədən sonra Q1 query-sinin nəticəsi:

```
  month  | revenue  | orders 
---------+----------+--------
 2026-08 | 15099.80 |    635
 2026-09 | 14347.90 |    592
 2026-10 | 14788.60 |    655
 2026-11 |   935.10 |     49
(4 rows)
```

8 sifarişin statusu `completed`-dən `refunded`-ə dəyişdiyi üçün əvvəlki üç ayın `revenue` göstəricisi və sifariş sayı azaldı (məsələn, avqustda 637-dən 635-ə), noyabr ayı isə əlavə olundu. "SQL sualları" bölməsindəki nəticələr yalnız `orders_2026_08_10.csv` faylı yükləndikdən sonrakı ilkin vəziyyəti əks etdirir.