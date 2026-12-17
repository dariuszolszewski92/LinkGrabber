package pl.linkgrabber.share

import android.content.Intent
import android.os.Bundle
import androidx.activity.compose.setContent
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

/** Okienko z menu „Udostępnij”: link, Muzyka/Film, pobierz na telefonie albo na komputerze, wynik. */
class ShareActivity : LgActivity() {
    private var urls: List<String> = emptyList()
    private val phoneStarted = mutableStateOf(false)
    private val savedLink = mutableStateOf(false)
    private val ask = PlaylistAsk()
    private var started = 0

    /** „Pobierz”: pobieranie w tle, postęp widać w aplikacji. Playlista – najpierw wybór utworów. */
    private fun phone(kind: String) {
        started = ask.start(this, urls, kind)
        savedLink.value = kind == "link"
        if (!ask.waiting) phoneStarted.value = true
    }

    /** Po oknie wyboru: gdy coś zlecono – komunikat jak zwykle; anulowane – okienko zostaje. */
    private fun picked(n: Int) {
        started += n
        if (!ask.waiting && started > 0) phoneStarted.value = true
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        urls = Links.extract(
            intent.getStringExtra(Intent.EXTRA_TEXT),
            intent.getStringExtra(Intent.EXTRA_SUBJECT),
            intent.getStringExtra(Intent.EXTRA_TITLE),
            intent.dataString,
        )
        val store = Store(this)
        setContent {
            LgTheme {
                PlaylistAskHost(ask, ::picked)
                ShareSheet(
                    urls = urls,
                    store = store,
                    phoneStarted = phoneStarted.value,
                    savedLink = savedLink.value,
                    onPhone = ::phone,
                    onClose = { finish() },
                    onOpenSettings = {
                        startActivity(Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
                        finish()
                    },
                )
            }
        }
    }
}

@Composable
private fun ShareSheet(
    urls: List<String>, store: Store, phoneStarted: Boolean, savedLink: Boolean, onPhone: (String) -> Unit,
    onClose: () -> Unit, onOpenSettings: () -> Unit,
) {
    val scope = rememberCoroutineScope()
    val targets = remember { store.targets() }
    var sending by remember { mutableStateOf(false) }
    var result by remember { mutableStateOf<SendResult?>(null) }
    var kind by remember { mutableStateOf(store.kind) }

    fun go(a: Action) {
        if (sending) return
        sending = true
        result = null
        scope.launch {
            val r = Sender.send(targets, urls, a, if (a == Action.DL && kind != "link") kind else null)
            sending = false
            result = r
            if (r.isSuccess()) {
                delay(1800)
                onClose()
            }
        }
    }

    if (phoneStarted) LaunchedEffect(Unit) { delay(2600); onClose() }

    // przyciemnione tło: dotknięcie poza kartą zamyka okienko
    Box(
        Modifier.fillMaxSize().clickable(
            interactionSource = remember { MutableInteractionSource() }, indication = null, onClick = onClose,
        ),
        contentAlignment = Alignment.BottomCenter,
    ) {
        Surface(
            shape = RoundedCornerShape(topStart = 28.dp, topEnd = 28.dp),
            color = MaterialTheme.colorScheme.surfaceContainerLow,
            modifier = Modifier.widthIn(max = 560.dp).fillMaxWidth()
                .clickable(interactionSource = remember { MutableInteractionSource() }, indication = null) {},
        ) {
            Column(
                Modifier.navigationBarsPadding().padding(start = 18.dp, end = 18.dp, top = 18.dp, bottom = 14.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                Header(stringResource(R.string.app_name), null)

                if (urls.isEmpty()) {
                    Message(stringResource(R.string.res_no_link), false)
                    CloseRow(onClose)
                } else if (phoneStarted) {
                    LinkPreview(urls)
                    Message(stringResource(if (savedLink) R.string.link_saved else R.string.to_phone_started), true)
                    TextButton(onClick = onOpenSettings, modifier = Modifier.fillMaxWidth()) {
                        Text(stringResource(R.string.show_progress))
                    }
                } else {
                    LinkPreview(urls)
                    val r = result
                    if (sending) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            CircularProgressIndicator(Modifier.size(20.dp), strokeWidth = 2.dp)
                            Text(
                                stringResource(R.string.sending), Modifier.padding(start = 12.dp),
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    } else if (r != null) {
                        val (text, good, detail) = describe(r)
                        Message(text, good, detail)
                    }
                    if (r?.isSuccess() != true) {
                        KindChoice(kind) { kind = it; store.kind = it }
                        Button(
                            onClick = { onPhone(kind) }, enabled = !sending,
                            modifier = Modifier.fillMaxWidth().heightIn(min = 54.dp),
                        ) {
                            Text(
                                stringResource(if (kind == "link") R.string.save_link else R.string.download),
                                fontSize = 17.sp, fontWeight = FontWeight.SemiBold,
                            )
                        }
                        if (targets.isNotEmpty()) {    // komputer połączony (opcjonalnie)
                            PairOfButtons(
                                stringResource(R.string.save_only), { go(Action.SAVE) },
                                stringResource(R.string.dl_pc), { go(Action.DL) },
                                enabled = !sending, outlinedBoth = true,
                            )
                        }
                    }
                    if (r != null && !r.isSuccess()) CloseRow(onClose)
                }
                Spacer(Modifier.height(2.dp))
            }
        }
    }
}

@Composable
private fun LinkPreview(urls: List<String>) {
    Column {
        Text(
            urls.first(), maxLines = 2, overflow = TextOverflow.Ellipsis, fontSize = 14.sp,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        if (urls.size > 1) {
            Text(
                stringResource(R.string.more_links, urls.size - 1), fontSize = 13.sp,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

@Composable
private fun CloseRow(onClose: () -> Unit) {
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
        TextButton(onClick = onClose) { Text(stringResource(R.string.close)) }
    }
}
