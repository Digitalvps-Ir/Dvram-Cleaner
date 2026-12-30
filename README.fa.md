[نسخهٔ نهایی X28 و نکات ارتقا](ports/x28-23.05/RELEASE.fa.md)

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/dvram-hero-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/dvram-hero-light.svg">
  <img src="docs/assets/dvram-hero-dark.svg" alt="Dvram Cleaner — مدیریت درخواستی حافظه، کش و zram در OpenWrt" width="1280">
</picture>

# Dvram Cleaner

**ابزار متمرکز مدیریت حافظه برای روتر OpenWrt**<br>وضعیت را ببین، کش را بشناس و با اختیار خودت اقدام کن

[![Validate sources](https://github.com/Digitalvps-Ir/Dvram-Cleaner/actions/workflows/validate.yml/badge.svg)](https://github.com/Digitalvps-Ir/Dvram-Cleaner/actions/workflows/validate.yml) [![OpenWrt LuCI](https://img.shields.io/badge/OpenWrt-LuCI-0099c7?style=flat-square)](https://openwrt.org/docs/guide-user/luci/start) [![Core C and ucode](https://img.shields.io/badge/Core-C_%2B_ucode-237a5a?style=flat-square)](README.md#how-it-works) [![GPL-2.0-only](https://img.shields.io/badge/License-GPL--2.0--only-687782?style=flat-square)](COPYING)

[**دانلود نسخه‌ها**](https://github.com/Digitalvps-Ir/Dvram-Cleaner/releases) · [**معماری و راهنمای کامل**](README.md) · [**گزارش تست‌ها**](docs/PUBLICATION-2026-12-26.md) · [**English**](README.md)

</div>

---

## کار کمتر در پس‌زمینه، کنترل روشن‌تر

Dvram ابزارهای RAM، کش، zram و منابع را در LuCI کنار هم قرار می‌دهد. رابط برنامه **انگلیسی** است؛ چیدمان واکنش‌گرا دارد و فونت را از تم فعال، از جمله **Vantage**، می‌گیرد. اطلاعات با درخواست خوانده می‌شوند و تغییر حافظه به تأیید کاربر نیاز دارد

**بدون worker دائمی Dvram · بدون پاک‌سازی زمان‌بندی‌شده · بدون فونت همراه · بدون تلاش مجدد در پس‌زمینه**

## داخل جعبه‌ابزار

| بخش | کاربرد |
| :--- | :--- |
| 🧠 **Memory** | نمای RAM و Swap و شمارنده‌های تکمیلی هنگام درخواست |
| 🧹 **Cache** | سه حالت آزادسازی دستی، راهنمای زمینه‌ای و نمایش حافظه قبل و بعد |
| 🗜️ **zram** | جزئیات دستگاه، تنظیمات و عملیات دستی تأییدشده |
| 📊 **Resources** | خواندن درخواستی منابع و ظرفیت فایل‌سیستم در نسخهٔ اختیاری APK |
| ⚙️ **هستهٔ C و ucode** | خواندن با بافر محدود و واگذاری عملیات پشتیبانی‌شده به helper با مسیر ثابت |
| 🎨 **هماهنگی با تم** | تب‌ها و کنترل‌های فشرده، چیدمان موبایل و تایپوگرافی تم فعال |

## کدام نسخه برای دستگاه توست؟

> [!IMPORTANT]
> نسخه را با **firmware، معماری و package manager** تطبیق بده؛ APK و IPK دو مسیر مستقل‌اند و عدد نسخهٔ بالاتر به معنی سازگاری نیست

| | OpenWrt 25.12 | X28 با OpenWrt فروشنده 23.05.5 |
| :--- | :--- | :--- |
| نسخه | `1.6.8-r2` | `1.6.7-12` پیش‌انتشار |
| قالب | APK امضاشده | IPK / opkg |
| معماری | `x86_64` یا `aarch64_cortex-a53` | `aarch64_generic` |
| خروجی | Full، Lite و Resources | Full و آداپتور اختیاری سرویس zram |
| وضعیت | آزمایشی؛ بسته‌های آزمایشگاه موجود | تطابق فایل‌های نصب‌شده قبلاً بررسی شده؛ پذیرش شبکه هنوز باز است |
| دریافت | [دانلود APK](https://github.com/Digitalvps-Ir/Dvram-Cleaner/releases/tag/v1.6.8-r2) | [دانلود IPK مخصوص X28](https://github.com/Digitalvps-Ir/Dvram-Cleaner/releases/tag/x28-v1.6.7-12) |

[گزارش نسخهٔ ۱۲](docs/X28-R12.fa.md) · [پیش‌نمایش موبایل X28 و گزارش آزمون](docs/X28-R10.fa.md)
| راهنما | [ساخت و نصب](docs/OPENWRT-25.12.md) | [سازگاری، وابستگی‌ها و ساخت](ports/x28-23.05/README.md) |

Full و Lite جایگزین یکدیگرند و Resources اختیاری است. Lite و Resources فعلاً در مسیر APK منتشر شده‌اند؛ مسیر X28 فقط Full دارد. منوها زیر **Services** قرار دارند

<details>
<summary><strong>حجم فایل‌های نصب و بررسی صحت</strong></summary>

اعداد زیر حجم فایل نصب‌اند، نه فضای پس از نصب یا مصرف RAM

| بسته | APK / x86_64 | APK / aarch64_cortex-a53 | IPK / X28 |
| :--- | ---: | ---: | ---: |
| Full | 18,289 B | 18,018 B | 21,376 B |
| Lite | 6,573 B | 6,619 B | — |
| Resources | 5,978 B | 6,103 B | — |
| آداپتور اختیاری zram | — | — | 989 B |

هر Release آرشیو سورس و SHA256SUMS دارد. ZIP هر معماری APK، کلید عمومی و checksum داخلی را هم دارد. پیش از نصب، صحت فایل‌ها و اعتماد به کلید را بررسی کن. آداپتور اختیاری X28 با `zram-swap` تداخل بسته دارد؛ جایگزینی سرویس فروشنده به بررسی دستگاه نیاز دارد

[مشخصات دقیق فایل‌ها](docs/validation/publication-assets.json)

</details>

## معماری و اعتبارسنجی

درخواست پنل از RPC و کنترل دسترسی عبور می‌کند؛ خواندن‌ها به مسیر C با parser محدود می‌روند و عملیات دستی از محافظ‌های مشترک قفل، cooldown و حسگرهای موجود فشار/ترافیک استفاده می‌کنند. در X28، Overview فقط meminfo را می‌خواند و جزئیات بیشتر هنگام درخواست دریافت می‌شوند

[نمودار معماری](README.md#how-it-works) · [تست‌های GitHub Actions](https://github.com/Digitalvps-Ir/Dvram-Cleaner/actions/workflows/validate.yml) · [نتایج و حدود آزمون‌ها](docs/PUBLICATION-2026-12-26.md)

> [!NOTE]
> **عدد Free RAM تنها معیار موفقیت نیست.** آزادسازی کش ممکن است بعداً I/O و CPU لازم برای بازسازی آن را بالا ببرد. نبود حسگر اختیاری، تضمین بی‌اثر بودن عملیات روی تأخیر نیست؛ پاک‌سازی کش و Compact خودکار زمان‌بندی نشده‌اند

<details>
<summary><strong>بررسی شبکه: چه چیزی هنوز باز است؟</strong></summary>

یک callback آمار حدود **۱۶ میلی‌ثانیه‌ای** در hw_nat و یک پاسخ دیررس **۶۰۳ میلی‌ثانیه‌ای** در مسیر NIC/رادیو ثبت شدند. آزمون‌های IRQ، مهار اسکن و جابه‌جایی تایمر همهٔ شروط CPU، سرعت و تأخیر را تأیید نکردند؛ تنظیمات برگشتند و به‌عنوان فیکس دائمی منتشر نشده‌اند

کابل یا کلاینت دوم برای کنترل مستقل موجود نبود. تضمین صفرشدن جیتر، صفر packet loss یا ثابت‌ماندن سرعت مطرح نشده است

[گزارش کامل PktMon](docs/X28-PKTMON-2026-12-26.fa.md)

</details>

## سورس و مستندات

[راهنمای اصلی](README.md) · [تغییرات نسخه‌ها](CHANGELOG.md) · [یادداشت X28](ports/x28-23.05/RELEASE.fa.md) · [ابزارهای آزمایشگاهی مستقل](labs/windows-pktmon)

کلید خصوصی امضا، رمز، بکاپ تنظیمات و packet capture خام خانگی منتشر نمی‌شوند. تصاویر docs/screenshots تاریخی‌اند؛ هدر این صفحه یک تصویرسازی برند است، نه تصویر پنل یا اندازه‌گیری عملکرد

---

<div align="center">

**Dvram Cleaner** · [DigitalVPS](https://github.com/Digitalvps-Ir)<br>[GPL-2.0-only](COPYING) · [گزارش اشکال](https://github.com/Digitalvps-Ir/Dvram-Cleaner/issues) · [English](README.md)

</div>
