package pl.linkgrabber.share

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/** Nagłówek jak na stronie: ikona, nazwa, podtytuł. */
@Composable
fun Header(title: String, subtitle: String?) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Image(painterResource(R.drawable.logo), contentDescription = null, modifier = Modifier.size(46.dp))
        Spacer(Modifier.width(12.dp))
        Column {
            Text(title, fontSize = 21.sp, fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.onSurface)
            if (subtitle != null) {
                Text(subtitle, fontSize = 14.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}

/** Dwa przyciski jak na stronie: „Zapisz” (obrys) i „Zapisz i pobierz” (wypełniony). */
@Composable
fun ActionButtons(enabled: Boolean, onAction: (Action) -> Unit) {
    PairOfButtons(
        stringResource(R.string.save), { onAction(Action.SAVE) },
        stringResource(R.string.save_dl), { onAction(Action.DL) },
        enabled = enabled,
    )
}

private val ButtonText = TextStyle(fontSize = 16.sp, fontWeight = FontWeight.SemiBold)
private val ButtonPad = PaddingValues(horizontal = 14.dp, vertical = 10.dp)

/**
 * Dwa przyciski obok siebie, a gdy napisy się nie mieszczą (wąski ekran, duża czcionka w systemie) –
 * jeden pod drugim, na całą szerokość. Napis nigdy nie jest ucinany.
 */
@Composable
fun PairOfButtons(
    secondary: String, onSecondary: () -> Unit,
    primary: String, onPrimary: () -> Unit,
    enabled: Boolean = true, enabledSecondary: Boolean = enabled, outlinedBoth: Boolean = false,
) {
    val measurer = rememberTextMeasurer()
    val density = LocalDensity.current
    BoxWithConstraints(Modifier.fillMaxWidth()) {
        val gap = 10.dp
        val need = with(density) {
            maxOf(measurer.measure(secondary, ButtonText).size.width, measurer.measure(primary, ButtonText).size.width)
                .toDp() + 14.dp * 2 + 8.dp
        }
        val side = need <= (maxWidth - gap) / 2
        val shape = RoundedCornerShape(11.dp)
        val sec: @Composable (Modifier) -> Unit = { m ->
            OutlinedButton(
                onClick = onSecondary, enabled = enabledSecondary, shape = shape, contentPadding = ButtonPad,
                modifier = m.heightIn(min = 52.dp),
                colors = ButtonDefaults.outlinedButtonColors(contentColor = MaterialTheme.colorScheme.onSurface),
            ) { Text(secondary, style = ButtonText, textAlign = TextAlign.Center) }
        }
        val pri: @Composable (Modifier) -> Unit = if (outlinedBoth) { m ->
            OutlinedButton(
                onClick = onPrimary, enabled = enabled, shape = shape, contentPadding = ButtonPad,
                modifier = m.heightIn(min = 52.dp),
                colors = ButtonDefaults.outlinedButtonColors(contentColor = MaterialTheme.colorScheme.onSurface),
            ) { Text(primary, style = ButtonText, textAlign = TextAlign.Center) }
        } else { m ->
            Button(
                onClick = onPrimary, enabled = enabled, shape = shape, contentPadding = ButtonPad,
                modifier = m.heightIn(min = 52.dp),
            ) { Text(primary, style = ButtonText, textAlign = TextAlign.Center) }
        }
        if (side) {
            Row(horizontalArrangement = Arrangement.spacedBy(gap), modifier = Modifier.fillMaxWidth()) {
                sec(Modifier.weight(1f))
                pri(Modifier.weight(1f))
            }
        } else {
            Column(verticalArrangement = Arrangement.spacedBy(gap), modifier = Modifier.fillMaxWidth()) {
                if (outlinedBoth) sec(Modifier.fillMaxWidth())
                pri(Modifier.fillMaxWidth())
                if (!outlinedBoth) sec(Modifier.fillMaxWidth())
            }
        }
    }
}

/** Komunikat o wyniku: zielony, czerwony albo neutralny. */
@Composable
fun Message(text: String, good: Boolean?, detail: String? = null) {
    val t = LocalTones.current
    val (bg, fg) = when (good) {
        true -> t.okBg to t.okFg
        false -> t.badBg to t.badFg
        null -> MaterialTheme.colorScheme.surfaceVariant to MaterialTheme.colorScheme.onSurface
    }
    Column(
        Modifier.fillMaxWidth().background(bg, RoundedCornerShape(12.dp)).padding(horizontal = 14.dp, vertical = 12.dp)
    ) {
        Text(text, color = fg, fontSize = 15.sp)
        if (detail != null) Text(detail, color = fg.copy(alpha = .8f), fontSize = 13.sp)
    }
}

/** Tekst wyniku i to, czy to sukces. */
@Composable
fun describe(r: SendResult): Triple<String, Boolean, String?> = when (r) {
    is SendResult.Done -> {
        val via = stringResource(if (r.via == Kind.LOCAL) R.string.via_local else R.string.via_relay)
        when (r.status) {
            "ok" -> Triple(stringResource(R.string.res_ok), true, via)
            "saved" -> Triple(stringResource(R.string.res_saved), true, via)
            else -> Triple(stringResource(R.string.res_bad), false, null)
        }
    }
    SendResult.NoTarget -> Triple(stringResource(R.string.res_no_target), false, null)
    SendResult.Gone -> Triple(stringResource(R.string.res_gone), false, null)
    SendResult.Failed -> Triple(stringResource(R.string.res_failed), false, null)
}

fun SendResult.isSuccess() = this is SendResult.Done && status != "bad"
