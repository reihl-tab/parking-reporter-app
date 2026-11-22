package io.github.reihlinstinct.reporter.ui

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import io.github.reihlinstinct.reporter.core.DraftPhotoSet
import io.github.reihlinstinct.reporter.core.ReviewDraft
import io.github.reihlinstinct.reporter.i18n.LocalStrings

/**
 * Photo list of the CURRENT report: the primary photo (shown above) plus the added ones, with add and remove.
 * The 5-photo limit is a local one. The primary photo cannot be removed here.
 */
@Composable
fun PhotoStrip(draft: ReviewDraft, busy: Boolean, onAdd: () -> Unit, onRemove: (String) -> Unit, onCamera: () -> Unit) {
    val s = LocalStrings.current
    Column(Modifier.fillMaxWidth().padding(vertical = 8.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Text(s.t("photos.count_label") + " " + draft.photoCount + "/" + DraftPhotoSet.MAX_PHOTOS, style = MaterialTheme.typography.titleMedium)
        draft.extraPhotos.forEachIndexed { index, photo ->
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                Text(s.t("photos.extra_label") + " " + (index + 2), modifier = Modifier.weight(1f))
                TextButton(enabled = !busy, onClick = { onRemove(photo.evidence.stableId) }) { Text(s.t("photos.remove")) }
            }
        }
        OutlinedButton(enabled = !busy && draft.photoCount < DraftPhotoSet.MAX_PHOTOS, onClick = onAdd, modifier = Modifier.fillMaxWidth()) {
            Text(s.t("photos.add_gallery"))
        }
        OutlinedButton(enabled = !busy && draft.photoCount < DraftPhotoSet.MAX_PHOTOS, onClick = onCamera, modifier = Modifier.fillMaxWidth()) {
            Text(s.t("photos.add_camera"))
        }
        if (draft.extraPhotos.isNotEmpty()) Text(s.t("photos.send_note"), style = MaterialTheme.typography.bodySmall)
    }
}
