from pathlib import Path
import unittest
class ReviewOcrThreadBoundaryTest(unittest.TestCase):
    def test_worker_only_computes_candidates_and_main_commits_state(self):
        text=(Path(__file__).resolve().parents[1]/'app/src/main/java/io/github/reihlinstinct/reporter/ui/ReviewScreen.kt').read_text()
        block=text.split('suspend fun recognize()',1)[1].split('LaunchedEffect(initial.evidence.stableId, image)',1)[0]
        self.assertTrue(block.lstrip().startswith('= withContext(Dispatchers.Main.immediate)'))
        worker=block.split('val found = withContext(Dispatchers.Default) {',1)[1].split('withContext(Dispatchers.Main.immediate)',1)[0]
        for token in ('plates =','draft =','recognizing =','ocrStatus ='):self.assertNotIn(token,worker)
        self.assertIn('NonCancellable + Dispatchers.Main.immediate',block)
