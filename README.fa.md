<div dir="rtl" lang="fa">

[نسخهٔ نهایی X28 و نکات ارتقا](ports/x28-23.05/RELEASE.fa.md)

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/dvram-hero-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/dvram-hero-light.svg">
  <img src="docs/assets/dvram-hero-dark.svg" alt="Dvram Cleaner، مدیریت درخواستی حافظه، کش و zram در OpenWrt" width="1280">
</picture>

# Dvram Cleaner

**مدیریت حافظه در OpenWrt**<br>پیش از هر تغییر، وضعیت رم، کش و حافظهٔ فشرده را بررسی کنید.

[![Validate sources](https://github.com/Digitalvps-Ir/Dvram-Cleaner/actions/workflows/validate.yml/badge.svg)](https://github.com/Digitalvps-Ir/Dvram-Cleaner/actions/workflows/validate.yml) [![OpenWrt LuCI](https://img.shields.io/badge/OpenWrt-LuCI-0099c7?style=flat-square)](https://openwrt.org/docs/guide-user/luci/start) [![Core C and ucode](https://img.shields.io/badge/Core-C_%2B_ucode-237a5a?style=flat-square)](README.md#how-it-works) [![GPL-2.0-only](https://img.shields.io/badge/License-GPL--2.0--only-687782?style=flat-square)](COPYING)

[**دانلود نسخه‌ها**](https://github.com/Digitalvps-Ir/Dvram-Cleaner/releases) · [**معماری و راهنمای کامل**](README.md) · [**نتایج آزمون‌ها**](docs/PUBLICATION-2026-12-26.md) · [**English**](README.md)

</div>

---

## مشاهدهٔ وضعیت حافظه

در پنل **LuCI** از منوی **Services** وارد **Dvram Cleaner** شوید. برنامه هنگام باز کردن پنل یا ارسال درخواست تازه، وضعیت حافظه را می‌خواند. تغییر تنظیمات حافظه به تأیید شما نیاز دارد.

رابط انگلیسی است و از قلم پوستهٔ فعال، از جمله **Vantage**، استفاده می‌کند. برنامه پردازش دائمی ندارد، کش را طبق زمان‌بندی پاک نمی‌کند و در پس‌زمینه دوباره درخواست نمی‌فرستد.

## بخش‌های پنل

| بخش | کاربرد |
| :--- | :--- |
| **Memory** | نمایش رم، فضای مبادله و شمارنده‌های تکمیلی |
| **Cache** | سه روش پاک‌سازی دستی و مقایسهٔ حافظه پیش و پس از اجرا |
| **zram** | نمایش مشخصات حافظهٔ فشرده و تغییر تنظیمات با تأیید شما |
| **Resources** | نمایش مصرف منابع و ظرفیت سامانهٔ فایل در بستهٔ اختیاری APK |
| **هستهٔ C و ucode** | خواندن داده‌ها با بافر محدود و فراخوانی ابزار کمکی از مسیر ثابت |
| **نمایش** | چیدمان متناسب با صفحهٔ گوشی و قلم پوستهٔ فعال |

## انتخاب نسخهٔ سازگار با روتر

> [!IMPORTANT]
> پیش از نصب، نسخهٔ میان‌افزار، معماری پردازنده و مدیر بستهٔ روتر را بررسی کنید. بسته‌های APK و IPK جایگزین یکدیگر نیستند.

| | OpenWrt 25.12 | X28 با OpenWrt فروشنده 23.05.5 |
| :--- | :--- | :--- |
| نسخه | `1.6.8-r2` | `1.6.7-12` پیش‌انتشار |
| قالب | APK امضاشده | IPK / opkg |
| معماری | `x86_64` یا `aarch64_cortex-a53` | `aarch64_generic` |
| خروجی | Full، Lite و Resources | Full و آداپتور اختیاری سرویس zram |
| وضعیت | آزمایشی؛ بسته‌های آزمایشگاه موجود | تطابق فایل‌های نصب‌شده قبلاً بررسی شده؛ پذیرش شبکه هنوز باز است |
| دریافت | [دانلود APK](https://github.com/Digitalvps-Ir/Dvram-Cleaner/releases/tag/v1.6.8-r2) | [دانلود IPK مخصوص X28](https://github.com/Digitalvps-Ir/Dvram-Cleaner/releases/tag/x28-v1.6.7-12) |
| راهنما | [ساخت و نصب](docs/OPENWRT-25.12.md) | [سازگاری، وابستگی‌ها و ساخت](ports/x28-23.05/README.md) |

[گزارش نسخهٔ ۱۲](docs/X28-R12.fa.md) · [پیش‌نمایش موبایل X28 و گزارش آزمون](docs/X28-R10.fa.md)

دو نسخهٔ **Full** و **Lite** را نمی‌توان هم‌زمان نصب کرد. بستهٔ **Resources** اختیاری است. نسخه‌های Lite و Resources فقط در قالب APK منتشر شده‌اند. برای X28 فقط نسخهٔ Full ارائه شده است.

<details>
<summary><strong>حجم فایل‌های نصب و بررسی صحت</strong></summary>

اعداد زیر حجم فایل نصب‌اند، نه فضای پس از نصب یا مصرف RAM

| بسته | APK / x86_64 | APK / aarch64_cortex-a53 | IPK / X28 |
| :--- | ---: | ---: | ---: |
| Full | 18,289 B | 18,018 B | 21,376 B |
| Lite | 6,573 B | 6,619 B | — |
| Resources | 5,978 B | 6,103 B | — |
| آداپتور اختیاری zram | — | — | 989 B |

هر انتشار شامل کد منبع و فهرست هش‌ها در فایل `SHA256SUMS` است. در بایگانی ZIP هر معماری APK، کلید عمومی و هش فایل‌ها نیز وجود دارد. پیش از نصب، هش فایل‌ها و اعتبار کلید عمومی را بررسی کنید. بستهٔ اختیاری مدیریت zram در X28 با `zram-swap` تداخل دارد. پیش از جایگزینی سرویس سازنده، سازگاری آن را با دستگاه بررسی کنید.

[مشخصات دقیق فایل‌ها](docs/validation/publication-assets.json)

</details>

## معماری و اعتبارسنجی

پنل درخواست‌ها را از طریق RPC می‌فرستد. برنامه پس از بررسی مجوزها، داده‌ها را در هستهٔ C با بافر محدود می‌خواند. برای عملیات دستی، قفل اجرا، فاصلهٔ زمانی بین دو عملیات و در صورت دسترسی، فشار حافظه و ترافیک بررسی می‌شوند. در X28، بخش **Overview** فقط اطلاعات `/proc/meminfo` را می‌خواند. جزئیات بیشتر با درخواست شما نمایش داده می‌شود.

[نمودار معماری](README.md#how-it-works) · [آزمون‌های GitHub Actions](https://github.com/Digitalvps-Ir/Dvram-Cleaner/actions/workflows/validate.yml) · [نتایج و حدود آزمون‌ها](docs/PUBLICATION-2026-12-26.md)

> [!NOTE]
> **برای ارزیابی حافظه، Free و Available را کنار هم ببینید.** پس از تخلیهٔ کش، خواندن دوبارهٔ فایل‌ها می‌تواند مصرف پردازنده و فعالیت دیسک را افزایش دهد. اگر حسگر در دسترس نباشد، نمی‌توان تأثیر عملیات بر تأخیر را رد کرد. پاک‌سازی کش و فشرده‌سازی مجدد به‌صورت خودکار انجام نمی‌شوند.

<details>
<summary><strong>کدام پرسش‌ها دربارهٔ کیفیت شبکه هنوز بی‌پاسخ‌اند؟</strong></summary>

در آزمون شبکه، خواندن آمار `hw_nat` حدود ۱۶ میلی‌ثانیه طول کشید. در مسیر بین کارت شبکه و رادیو نیز یک پاسخ با تأخیر ۶۰۳ میلی‌ثانیه ثبت شد. تغییرات آزمایشی در تنظیمات وقفه‌ها، اسکن و زمان‌سنج‌ها همهٔ معیارهای عملکرد را برآورده نکردند. تنظیمات به حالت قبل برگشتند و این تغییرات در نسخهٔ نهایی اعمال نشدند.

برای مقایسهٔ مستقل، کابل یا دستگاه دوم در دسترس نبود. این آزمون ثابت نمی‌کند که جیتر یا تعداد بسته‌های ازدست‌رفته به صفر می‌رسد یا سرعت ثابت می‌ماند.

[گزارش کامل PktMon](docs/X28-PKTMON-2026-12-26.fa.md)

</details>

## کد منبع و مستندات

[راهنمای اصلی](README.md) · [تغییرات نسخه‌ها](CHANGELOG.md) · [یادداشت X28](ports/x28-23.05/RELEASE.fa.md) · [ابزارهای آزمایشگاهی مستقل](labs/windows-pktmon)

کلید خصوصی امضا، رمزها، نسخهٔ پشتیبان تنظیمات و داده‌های خام ترافیک خانگی منتشر نمی‌شوند. تصاویر پوشهٔ `docs/screenshots` مربوط به نسخه‌های پیشین‌اند. تصویر بالای این صفحه طرح معرفی محصول است و عملکرد آن را نشان نمی‌دهد.

---

<div align="center">

**Dvram Cleaner** · [DigitalVPS](https://github.com/Digitalvps-Ir)<br>[GPL-2.0-only](COPYING)

[گزارش اشکال](https://github.com/Digitalvps-Ir/Dvram-Cleaner/issues) · [English](README.md)

</div>



## نسخهٔ یکپارچهٔ DvTools

در پنل یکپارچهٔ DvTools از زبانهٔ حافظه به کنترل‌های کامل Dvram بروید. پیش از تغییر بسته‌ها نسخهٔ پشتیبان بگیرید.

</div>
