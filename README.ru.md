[English](README.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-TW.md) | [日本語](README.ja.md) | [Русский](README.ru.md)

<div align="center">

<img src="https://raw.githubusercontent.com/ErisPulse/ErisPulse/main/.github/assets/ErisPulseLogo.png" width="180" alt="ErisPulse-SandboxAdapter" />

# ErisPulse-SandboxAdapter

**Адаптер ErisPulse Sandbox — тест бота в веб-интерфейсе**

<p>
  <a href="https://github.com/ErisPulse/ErisPulse/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge" alt="License"></a>
  <img src="https://raw.githubusercontent.com/ErisPulse/.github/main/assets/badges/adapter.svg" alt="ErisPulse">
</p>

</div>

---

Адаптер-песочница для фреймворка [ErisPulse](https://github.com/ErisPulse/ErisPulse/): предоставляет веб-интерфейс для отладки и симуляции сообщений. Позволяет разрабатывать и тестировать бота без подключения к реальной платформе.

## Возможности

- **Веб-интерфейс**: встроенный браузерный интерфейс для тестирования по адресу `http://localhost:8000/sandbox/`
- **Симуляция сообщений**: создавайте виртуальных друзей или групповые чаты и отправляйте сообщения от их имени
- **Соответствие стандартному адаптеру**: полностью симулирует стандартный адаптер, испуская стандартные события OneBot12
- **Цепной Send DSL**: поддерживает цепное построение сообщений (Text, Image, Face, At, Reply и т.д.)
- **Регистронезависимые методы**: имена методов можно вызывать в любом регистре (например, `Text`, `text`, `TEXT`)
- **Отправка сырых OneBot12**: отправка сырых сегментов сообщений OneBot12 через `Raw_ob12`

> Версия: v4.0.0

## Установка

```bash
pip install ErisPulse-SandboxAdapter
# или epsdk install sandbox
```

## Конфигурация

При первом запуске конфигурация по умолчанию генерируется автоматически.

```toml
# config.toml
[SandboxAdapter]
self_id = "sandbox_bot"        # ID бота песочницы (необязательно, по умолчанию: sandbox_bot)
enable = true                  # Включить адаптер (необязательно, по умолчанию: true)
ws_token = ""                  # Token аутентификации WebSocket веб-панели (обязателен для ws-инъекции; пустой отклоняет все)
host = "127.0.0.1"             # Адрес прослушивания веб-сервиса (по умолчанию loopback; для внешнего доступа задайте "0.0.0.0")
```

> **Миграция (4.2.5)**: инъекция через WebSocket теперь требует `?token=`, совпадающий с `ws_token`; пустой `ws_token` отклоняет все ws-соединения (код закрытия 1008). Задайте непустой `ws_token` и откройте панель с `?token=<значение>` (или введите его в диалоге). Веб-сервис по умолчанию прослушивает только loopback `127.0.0.1`; для внешнего доступа явно задайте `host = "0.0.0.0"`.

## Отправка сообщений

Адаптер песочницы поддерживает цепной DSL отправки сообщений со следующими возможностями:

### Базовые методы отправки

```python
# Отправка текста
adapter.Send.To("user", "123").Text("Hello")

# Отправка изображения
adapter.Send.To("user", "123").Image("image_url")

# Отправка эмодзи
adapter.Send.To("group", "456").Face(1)
```

### Цепные модификаторы

```python
# @пользователь
adapter.Send.To("group", "456").At("user123").Text("Hello")

# @все участники
adapter.Send.To("group", "456").AtAll().Text("Everyone")

# Ответ на сообщение
adapter.Send.To("group", "456").Reply("msg_id").Text("Reply")

# Цепная комбинация
adapter.Send.To("group", "456").At("user1").At("user2").Reply("msg_id").Text("Hello")
```

### Отправка сырых сообщений

```python
# Отправка сегментов сообщения в формате OneBot12
adapter.Send.To("group", "456").Raw_ob12([
    {"type": "text", "data": {"text": "Hello"}},
    {"type": "image", "data": {"file": "url"}}
])
```

### Регистронезависимые имена методов

Имена методов регистронезависимы:

```python
# Следующие вызовы эквивалентны
adapter.Send.To("user", "123").Text("hi")
adapter.Send.To("user", "123").text("hi")
adapter.Send.To("user", "123").TEXT("hi")
```

### Неподдерживаемые методы

При вызове неподдерживаемого метода автоматически отправляется текстовое уведомление:

```python
adapter.Send.To("user", "123").UnsupportedMethod("data")
# Фактически отправлено: "[不支持的发送类型] 方法名: UnsupportedMethod, 参数: [data]"
```

## Разработка

Адаптер песочницы может симулировать полный стандартный адаптер, помогая в разработке и отладке. При использовании убедитесь, что ваш код поддерживает несколько адаптеров. После получения события можно прочитать атрибут `platform` для определения платформы. Подробности реализации — в официальной документации ErisPulse.

## Использование

1. После запуска адаптера откройте `http://localhost:8000/sandbox/` (порт зависит от вашей конфигурации)
2. Добавьте виртуальных друзей или групповые чаты в веб-интерфейсе
3. Выберите чат и отправьте сообщение
4. Адаптер автоматически преобразует сообщение в стандартное событие OneBot12 и доставит его вашим модулям

## Веб-интерфейс

![ErisPulse-SandboxAdapter](.github/image.png)