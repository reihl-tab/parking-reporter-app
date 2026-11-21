package io.github.reihlinstinct.reporter

import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.test.platform.app.InstrumentationRegistry
import io.github.reihlinstinct.reporter.ui.SettingsScreen
import io.github.reihlinstinct.reporter.ui.theme.AppTheme
import io.github.reihlinstinct.reporter.i18n.AppCatalog
import io.github.reihlinstinct.reporter.i18n.UiPrefsLanguageStore
import io.github.reihlinstinct.reporter.security.ReporterSettings
import java.io.File
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test

// Phone fixtures use NANPA fictitious/non-working 555-0100..0199 numbers.
// https://www.nanpa.com/numbering/555-line-numbers
class PassportLocalProfileTest {
    @get:Rule val compose = createComposeRule()
    @Test fun passportSavesLocalProfileWithoutAnIdAndNoInventedIdentity() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        UiPrefsLanguageStore.of(context).set(requireNotNull(AppCatalog.get(InstrumentationRegistry.getInstrumentation().targetContext).defaultLanguage).code)
        var saved: ReporterSettings? = null
        compose.setContent { AppTheme { SettingsScreen(null, save = { value, _, clear -> saved = value; clear() }, back = {}, basicSetup = true) } }
        compose.onNodeWithText("אין לי תעודת זהות").performScrollTo()
        compose.onNode(isToggleable()).performClick()
        compose.onNodeWithText("מספר דרכון").performScrollTo().performTextInput("SYNTHETIC-PASSPORT")
        // Issue #295: the save button requires every reporter field filled and valid.
        compose.onNodeWithText("שם פרטי").performTextInput("בדיקה")
        compose.onNodeWithText("שם משפחה").performTextInput("מדווח")
        compose.onNodeWithText("טלפון").performScrollTo().performTextReplacement("+12025550100")
        compose.onNodeWithText("אימייל").performScrollTo().performTextReplacement("synthetic@example.com")
        compose.onNodeWithText("במצב דרכון נשלח בממשק", substring = true).assertDoesNotExist()
        File(context.filesDir, "passport-local-profile-synthetic.png").outputStream().use { compose.onNode(isRoot() and hasAnyDescendant(hasText("טלפון"))).captureToImage().asAndroidBitmap().compress(android.graphics.Bitmap.CompressFormat.PNG, 100, it) }
        compose.onNodeWithText("שמור והמשך").performScrollTo().performClick()
        compose.runOnIdle { assertTrue(saved!!.passportMode); assertEquals("SYNTHETIC-PASSPORT", saved?.passportNumber); assertEquals("", saved?.idNumber) }
    }

    @Test fun passportDeletionRequiresConfirmationAndWaitsForAuthenticatedCallback() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        UiPrefsLanguageStore.of(context).set(AppCatalog.defaultCode(context))
        val catalog = AppCatalog.get(context)
        val strings = io.github.reihlinstinct.reporter.i18n.Strings(catalog, AppCatalog.defaultCode(context))
        val stored = ReporterSettings("בדיקה", "מדווח", "+12025550100", "", "synthetic@example.invalid",
            passportMode = true, passportNumber = "SYNTHETIC-PASSPORT")
        var requests = 0
        var saves = 0
        var authenticated: (() -> Unit)? = null
        compose.setContent { AppTheme { SettingsScreen(stored, { _, _, _ -> saves++ }, {},
            deleteSavedPassport = { cleared -> requests++; authenticated = cleared }) } }
        val delete = strings.t("settings.passport.delete")
        val confirm = strings.t("settings.passport.delete_confirm")
        compose.onNodeWithText(delete).performScrollTo().performClick()
        compose.onNodeWithText(strings.t("common.cancel")).performClick()
        compose.runOnIdle { assertEquals(0, requests); assertEquals(0, saves) }
        compose.onNodeWithText(delete).performScrollTo().performClick()
        compose.onNodeWithText(confirm).performClick()
        compose.runOnIdle { assertEquals(1, requests); assertEquals(0, saves); assertNotNull(authenticated) }
        // The host has not authenticated deletion yet. The local field must remain.
        compose.onNodeWithText(strings.t("settings.passport.number")).performScrollTo()
            .assert(SemanticsMatcher.expectValue(androidx.compose.ui.semantics.SemanticsProperties.InputText, androidx.compose.ui.text.AnnotatedString("SYNTHETIC-PASSPORT")))
        // EditableText is intentionally masked. Test the displayed privacy boundary
        // separately from InputText, which retains the synthetic in-memory value.
        compose.onNodeWithText(strings.t("settings.passport.number"))
            .assert(SemanticsMatcher.expectValue(androidx.compose.ui.semantics.SemanticsProperties.EditableText, androidx.compose.ui.text.AnnotatedString("•".repeat("SYNTHETIC-PASSPORT".length))))
        compose.runOnIdle { authenticated!!.invoke() }
        compose.onNodeWithText(strings.t("settings.passport.number")).assert(SemanticsMatcher.expectValue(androidx.compose.ui.semantics.SemanticsProperties.EditableText, androidx.compose.ui.text.AnnotatedString("")))
        compose.onNodeWithText(strings.t("settings.passport.number")).assert(SemanticsMatcher.expectValue(androidx.compose.ui.semantics.SemanticsProperties.InputText, androidx.compose.ui.text.AnnotatedString("")))
        compose.runOnIdle { assertEquals(1, requests); assertEquals(0, saves) }
    }

}
