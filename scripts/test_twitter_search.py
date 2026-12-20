import os
import sys
import unittest
from unittest.mock import patch

import twitter_search as search


@patch.dict(os.environ, {"TWITTER_API_KEY": "old", "BLIPBIRD_API_KEY": "test"}, clear=True)
@patch.object(search.requests, "get")
class SearchTests(unittest.TestCase):
    def test_cli_credentials_and_empty_results(self, get):
        get.return_value.status_code = 200
        get.return_value.json.return_value = {"tweets": []}
        with patch.object(sys, "argv", ["search", "AI", "--provider", "blipbird"]):
            with self.assertRaises(SystemExit) as result:
                search.main()
        self.assertEqual(result.exception.code, 0)
        get.assert_called_once()
        self.assertEqual(get.call_args.args[0], "https://api.blipbird.com/twitter/tweet/advanced_search")
        self.assertEqual(get.call_args.kwargs["headers"]["X-API-Key"], "test")
        self.assertFalse(get.call_args.kwargs["allow_redirects"])

    def test_rejects_legacy_positional_key_and_missing_new_key(self, get):
        del os.environ["BLIPBIRD_API_KEY"]
        for args in (["old", "AI"], ["AI"]):
            with patch.object(sys, "argv", ["search", *args, "--provider", "blipbird"]):
                with self.assertRaises(SystemExit) as result:
                    search.main()
            self.assertEqual(result.exception.code, 1)
        get.assert_not_called()

    def test_repeated_cursor_and_initial_failure(self, get):
        get.return_value.status_code = 200
        get.return_value.json.return_value = {"tweets": [{"id": "1"}], "has_next_page": True,
                                              "next_cursor": "repeat"}
        search.fetch_all_tweets("test", "AI", blipbird=True)
        self.assertEqual(get.call_count, 2)
        self.assertEqual(get.call_args.kwargs["params"]["cursor"], "repeat")
        get.return_value.status_code = 410
        get.return_value.raise_for_status.side_effect = search.requests.HTTPError("410 Gone")
        with self.assertRaises(search.TwitterSearchError):
            search.fetch_all_tweets("old", "AI")
        self.assertEqual(get.call_args.args[0], search.API_BASE_URL)
