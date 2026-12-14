"""
This file tests token generation for val and veda APIs.
"""

import json
import unittest

from ddt import ddt, data, unpack
from unittest.mock import Mock, patch

from video_worker.generate_apitoken import val_tokengen, veda_tokengen
from video_worker.tests.utils import TEST_INSTANCE_YAML_FILE
from video_worker.utils import get_config


WORKER_SETTINGS = get_config(yaml_config_file=TEST_INSTANCE_YAML_FILE)


def _json_response(status_code, payload, text=''):
    """Build a requests-like Mock with both .text and .json()."""
    response = Mock(status_code=status_code, text=text or json.dumps(payload), content=payload)
    response.json = Mock(return_value=payload)
    return response


@ddt
@patch('video_worker.generate_apitoken.settings', WORKER_SETTINGS)
class GenerateApiTokenTest(unittest.TestCase):
    """
    GenerateApiToken test class.
    """

    @patch('video_worker.generate_apitoken.requests.post')
    @patch('video_worker.generate_apitoken.logger')
    def test_veda_tokengen_fail(self, mock_logger, mock_post):
        """
        Tests `veda_tokengen` method logs correct error message.
        """
        mock_post.return_value = _json_response(400, {})
        response = veda_tokengen()
        self.assertFalse(response)
        mock_logger.error.assert_called_with('[ENCODE_WORKER] VEDA token generation')

    @patch('video_worker.generate_apitoken.requests.post')
    @patch('video_worker.generate_apitoken.logger')
    def test_veda_tokengen_auth_fail(self, mock_logger, mock_post):
        """
        Tests `veda_tokengen` method logs correct error message when authorization fails.
        """
        access_token = 'dummy-val-token'
        mock_post.side_effect = [
            _json_response(200, {'access_token': access_token}),
            _json_response(400, {}),
        ]
        response = veda_tokengen()
        self.assertFalse(response)
        mock_logger.error.assert_called_with('[ENCODE_WORKER] VEDA token authorization')

    @patch('video_worker.generate_apitoken.requests.post')
    def test_veda_tokengen_sends_grant_in_body(self, mock_post):
        """
        Tests the OAuth token request carries `grant_type` in the form body.
        Django OAuth Toolkit (oauthlib 4) rejects query parameters on the token endpoint.
        """
        mock_post.return_value = _json_response(400, {})
        veda_tokengen()
        _, kwargs = mock_post.call_args
        self.assertNotIn('params', kwargs)
        self.assertEqual(kwargs['data'], {'grant_type': 'client_credentials'})

    @patch('video_worker.generate_apitoken.requests.post')
    def test_veda_tokengen(self, mock_post):
        """
        Tests `veda_tokengen` method works correctly.
        """
        access_token = 'dummy-val-token'
        auth_body = json.dumps({'access_token': access_token})
        token_resp = _json_response(200, {'access_token': access_token})
        auth_resp = Mock(status_code=200, text=auth_body)
        auth_resp.json = Mock(return_value={'access_token': access_token})
        mock_post.side_effect = [token_resp, auth_resp]
        response = veda_tokengen()
        response = json.loads(response)
        self.assertEqual(response['access_token'], access_token)

    @patch('video_worker.generate_apitoken.requests.post')
    @patch('video_worker.generate_apitoken.logger')
    def test_val_tokengen_fail(self, mock_logger, mock_post):
        """
        Tests `val_tokengen` method logs correct error message.
        """
        mock_post.return_value = _json_response(400, {})
        response = val_tokengen()
        self.assertFalse(response)
        mock_logger.error.assert_called_with('[ENCODE_WORKER] VAL token generation')

    @patch('video_worker.generate_apitoken.requests.post')
    def test_val_tokengen(self, mock_post):
        """
        Tests `val_tokengen` method works correctly.
        """
        access_token = 'dummy-val-token'
        mock_post.return_value = _json_response(200, {'access_token': access_token})
        response = val_tokengen()
        self.assertEqual(response, access_token)
