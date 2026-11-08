from onq.publisher import browser_verification_title

def test_recognizes_observed_browser_verification_without_claiming_project_access():
    assert browser_verification_title('Just a moment...')
    assert browser_verification_title('Verify you are human')
    assert not browser_verification_title('ChatGPT - CISC 204')
    assert not browser_verification_title('ChatGPT')
