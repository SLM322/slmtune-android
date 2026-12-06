package com.slmtune.app.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Apps
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.ChevronRight
import androidx.compose.material.icons.filled.Dns
import androidx.compose.material.icons.filled.ExpandMore
import androidx.compose.material.icons.filled.PowerSettingsNew
import androidx.compose.material.icons.filled.Route
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.VpnKey
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.slmtune.app.MainActivity
import com.slmtune.app.core.ShareLinks
import com.slmtune.app.core.Store
import com.slmtune.app.service.VpnState
import com.slmtune.app.service.human
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext

@Composable
fun HomeScreen(
    activity: MainActivity,
    onServers: () -> Unit,
    onRoutes: () -> Unit,
    onApps: () -> Unit,
    onSettings: () -> Unit,
) {
    val status by VpnState.status.collectAsState()
    val error by VpnState.error.collectAsState()
    val speed by VpnState.speed.collectAsState()
    val since by VpnState.since.collectAsState()
    val coreStatus by VpnState.coreStatus.collectAsState()
    val settings by Store.settings.collectAsState()
    val server = settings.servers.firstOrNull { it.id == settings.activeId } ?: settings.servers.firstOrNull()
    val on = status == VpnState.Status.Started
    val busy = status == VpnState.Status.Starting || status == VpnState.Status.Stopping
    val mixedPort by VpnState.mixedPort.collectAsState()
    var exit by remember(status, mixedPort) { mutableStateOf<String?>(null) }
    var now by remember { mutableLongStateOf(System.currentTimeMillis()) }
    var presetMenu by remember { mutableStateOf(false) }
    LaunchedEffect(status) {
        while (on) {
            now = System.currentTimeMillis()
            delay(1000)
        }
    }
    LaunchedEffect(status, mixedPort) {
        if (on && mixedPort > 0) {
            delay(1500)
            for (attempt in 1..3) {
                val result = withContext(Dispatchers.IO) { exitInfo(mixedPort) }
                exit = result
                if (result.startsWith("Выход VPN")) break
                delay(3000)
            }
        }
    }

    val presets = listOf("all" to "Весь трафик", "except_ru" to "Всё кроме РФ", "blocked" to "Только заблокированное")
    val preset = presets.firstOrNull { it.first == settings.preset }?.second ?: presets.last().second
    val verified = on && exit?.startsWith("Выход VPN") == true
    val statusColor = when {
        verified -> Slm.Ok
        on || busy -> Slm.Warn
        else -> Slm.Text2
    }
    val statusText = when (status) {
        VpnState.Status.Started -> when {
            verified -> "Туннель запущен · " + duration((now - since).coerceAtLeast(0))
            exit == null -> "Туннель запущен · проверяю сервер…"
            else -> "Туннель запущен · сервер не ответил на проверку"
        }
        VpnState.Status.Stopped -> "Отключено"
        VpnState.Status.Starting -> coreStatus.ifBlank { "Подключение…" }
        VpnState.Status.Stopping -> "Отключение…"
    }
    val shape = RoundedCornerShape(16.dp)

    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 14.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Box(Modifier.fillMaxWidth().padding(top = 14.dp)) {
            HeaderTrace(Modifier.align(Alignment.CenterEnd).fillMaxWidth(0.54f).height(48.dp))
            Column {
                Hint("SLMtune  " + com.slmtune.app.BuildConfig.VERSION_NAME)
                Text("Главное окно", fontSize = 25.sp, fontWeight = FontWeight.Bold, color = Slm.Text)
            }
        }

        Column(
            Modifier.fillMaxWidth().background(Brush.linearGradient(listOf(Slm.Card, Slm.Card2)), shape)
                .border(1.dp, Slm.Line, shape).padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Box(Modifier.size(7.dp).background(statusColor, CircleShape))
                Text(statusText, fontSize = 13.sp, fontWeight = FontWeight.SemiBold, color = statusColor)
            }
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                Box(
                    Modifier.size(52.dp).background(Slm.Tint, CircleShape).border(1.dp, Slm.Line, CircleShape),
                    contentAlignment = Alignment.Center,
                ) {
                    Icon(Icons.Filled.VpnKey, null, tint = Slm.Accent2, modifier = Modifier.size(24.dp))
                }
                Column(Modifier.weight(1f)) {
                    Text(server?.title ?: "Сервер не выбран", color = Slm.Text, fontSize = 20.sp,
                        fontWeight = FontWeight.Bold, maxLines = 2, overflow = TextOverflow.Ellipsis)
                    Hint(server?.let(ShareLinks::describe) ?: "Добавь ссылку или отсканируй QR-код")
                }
            }
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
                Button(
                    onClick = activity::toggleVpn, modifier = Modifier.weight(1f), enabled = status != VpnState.Status.Stopping,
                    shape = RoundedCornerShape(9.dp),
                    colors = ButtonDefaults.buttonColors(containerColor = Slm.Accent, contentColor = Color.White),
                ) {
                    Icon(Icons.Filled.PowerSettingsNew, null, modifier = Modifier.size(18.dp))
                    Spacer(Modifier.width(8.dp))
                    Text(if (on || busy) "Отключить" else "Подключить", fontWeight = FontWeight.SemiBold)
                }
                Surface(
                    onClick = onServers, shape = RoundedCornerShape(9.dp),
                    color = Slm.Card, border = BorderStroke(1.dp, Slm.Line),
                ) {
                    Box(Modifier.size(48.dp), contentAlignment = Alignment.Center) {
                        Icon(Icons.Filled.ExpandMore, "Выбрать сервер", tint = Slm.Accent2)
                    }
                }
            }
            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Hint("Маршрутизация")
                Box {
                    Surface(
                        onClick = { presetMenu = true }, modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(9.dp), color = Slm.Ink, border = BorderStroke(1.dp, Slm.Line),
                    ) {
                        Row(
                            Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Text(preset, Modifier.weight(1f), color = Slm.Text, fontSize = 14.sp)
                            Icon(Icons.Filled.ExpandMore, null, tint = Slm.Text2)
                        }
                    }
                    DropdownMenu(presetMenu, onDismissRequest = { presetMenu = false }) {
                        presets.forEach { (id, title) ->
                            DropdownMenuItem(
                                text = { Text(title) },
                                onClick = {
                                    presetMenu = false
                                    if (id != settings.preset) {
                                        Store.update { it.copy(preset = id) }
                                        if (on) activity.toast("Пресет применится при следующем подключении")
                                    }
                                },
                                trailingIcon = {
                                    if (id == settings.preset) Icon(Icons.Filled.Check, "Выбран", tint = Slm.Accent2)
                                },
                            )
                        }
                    }
                }
            }

            if (on) {
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    ConnectionMetric("Загрузка", "${human(speed.down)}/с", Slm.Ok, Modifier.weight(1f))
                    ConnectionMetric("Отдача", "${human(speed.up)}/с", Slm.Accent2, Modifier.weight(1f))
                    ConnectionMetric("Всего", human(speed.totalDown + speed.totalUp), Slm.Text, Modifier.weight(1f))
                }
                exit?.let { Text(it, color = if (verified) Slm.Text2 else Slm.Err, fontSize = 12.sp) }
            }
            error?.let { Text(it, color = Slm.Err, fontSize = 13.sp) }
        }

        SlmCard {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("Серверы", Modifier.weight(1f), color = Slm.Text, fontWeight = FontWeight.SemiBold)
                TextButton(onClick = onServers) { Text(if (settings.servers.isEmpty()) "Добавить" else "Открыть список") }
            }
            val preview = (listOfNotNull(server) + settings.servers.filter { it.id != server?.id }).take(3)
            preview.forEach { profile ->
                HorizontalDivider(color = Slm.Line)
                Row(
                    Modifier.fillMaxWidth().clickable(onClick = onServers).padding(vertical = 10.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    if (profile.id == server?.id) Icon(Icons.Filled.Check, "Выбран", tint = Slm.Accent2, modifier = Modifier.size(18.dp))
                    Column(Modifier.weight(1f)) {
                        Text(profile.title, maxLines = 1, overflow = TextOverflow.Ellipsis, color = Slm.Text, fontSize = 14.sp)
                        Hint(ShareLinks.describe(profile))
                    }
                    if (profile.pingMs >= 0) Hint("${profile.pingMs} мс")
                }
            }
        }

        SlmCard {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                Column(Modifier.weight(1f)) {
                    Text("ИИ через VPN", color = Slm.Text, fontWeight = FontWeight.SemiBold)
                    Hint("Правило для отмеченных ИИ-сервисов")
                }
                Switch(settings.aiViaVpn, { v -> Store.update { it.copy(aiViaVpn = v) } })
            }
        }

        SlmCard {
            HomeShortcut("Маршруты", Icons.Filled.Route, onRoutes)
            HorizontalDivider(color = Slm.Line)
            HomeShortcut("Приложения", Icons.Filled.Apps, onApps)
            HorizontalDivider(color = Slm.Line)
            HomeShortcut("Мои серверы", Icons.Filled.Dns) { activity.myServersOpen.value = true }
            HorizontalDivider(color = Slm.Line)
            HomeShortcut("Настройки", Icons.Filled.Settings, onSettings)
        }
        Spacer(Modifier.height(8.dp))
    }
}

@Composable
private fun HeaderTrace(modifier: Modifier) {
    val accent = Slm.Accent2
    Canvas(modifier) {
        val points = listOf(0f to .58f, .22f to .34f, .44f to .61f, .65f to .41f, .83f to .48f, 1f to .24f)
        val line = Path().apply {
            points.forEachIndexed { index, (x, y) ->
                val px = size.width * x
                val py = size.height * y
                if (index == 0) moveTo(px, py)
                else {
                    val (previousX, previousY) = points[index - 1]
                    val middle = size.width * (previousX + x) / 2
                    cubicTo(middle, size.height * previousY, middle, py, px, py)
                }
            }
        }
        drawPath(line, accent.copy(alpha = .38f), style = Stroke(width = 1.dp.toPx()))
        for ((x, y) in points.drop(1).dropLast(1)) {
            val center = Offset(size.width * x, size.height * y)
            drawCircle(accent.copy(alpha = .14f), 5.dp.toPx(), center)
            drawCircle(accent.copy(alpha = .85f), 1.5.dp.toPx(), center)
        }
    }
}

@Composable
private fun ConnectionMetric(label: String, value: String, color: Color, modifier: Modifier) {
    val shape = RoundedCornerShape(8.dp)
    Column(modifier.background(Slm.Ink, shape).border(1.dp, Slm.Line, shape).padding(7.dp)) {
        Text(value, fontFamily = FontFamily.Monospace, fontSize = 12.sp, color = color)
        Hint(label)
    }
}

@Composable
private fun HomeShortcut(title: String, icon: ImageVector, onClick: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().clickable(onClick = onClick).heightIn(min = 48.dp),
        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Icon(icon, null, tint = Slm.Accent2, modifier = Modifier.size(20.dp))
        Text(title, Modifier.weight(1f), color = Slm.Text, fontSize = 14.sp)
        Icon(Icons.Filled.ChevronRight, null, tint = Slm.Text3, modifier = Modifier.size(18.dp))
    }
}

/** "Вы в интернете как 104.28.x.x · NL · WARP" from Cloudflare's trace page (the app's own traffic goes through the tunnel). */
private fun exitInfo(port: Int): String = runCatching {
    // Through sing-box's local inbound: with separate cores running the app itself is outside the tunnel.
    require(port > 0)
    val proxy = java.net.Proxy(java.net.Proxy.Type.HTTP, java.net.InetSocketAddress("127.0.0.1", port))
    val c = java.net.URL("https://www.cloudflare.com/cdn-cgi/trace").openConnection(proxy) as java.net.HttpURLConnection
    c.connectTimeout = 15000
    c.readTimeout = 15000
    c.instanceFollowRedirects = false
    try {
        check(c.responseCode == 200)
        val kv = c.inputStream.use { String(it.readBytes()) }.lines().mapNotNull { l -> l.split('=', limit = 2).takeIf { it.size == 2 }?.let { it[0] to it[1] } }.toMap()
        check(!kv["ip"].isNullOrBlank())
        "Выход VPN ${kv["ip"]} · ${kv["loc"]}" + if (kv["warp"] == "on" || kv["warp"] == "plus") " · WARP" else ""
    } finally {
        c.disconnect()
    }
}.getOrElse { "Нет ответа через VPN: ${it.message}" }

fun duration(ms: Long): String {
    val s = ms / 1000
    return if (s >= 3600) "%d:%02d:%02d".format(s / 3600, s % 3600 / 60, s % 60) else "%02d:%02d".format(s / 60, s % 60)
}
