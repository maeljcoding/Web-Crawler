import unittest

from crawl import *


class TestNormalizeURL(unittest.TestCase):
    def test_https(self):
        self.assertEqual(
            normalize_url("https://www.boot.dev/blog/path"), "www.boot.dev/blog/path"
        )

    def test_https_trailing_slash(self):
        self.assertEqual(
            normalize_url("https://www.boot.dev/blog/path/"), "www.boot.dev/blog/path"
        )

    def test_http(self):
        self.assertEqual(
            normalize_url("http://www.boot.dev/blog/path"), "www.boot.dev/blog/path"
        )

    def test_http_trailing_slash(self):
        self.assertEqual(
            normalize_url("http://www.boot.dev/blog/path/"), "www.boot.dev/blog/path"
        )

    def test_uppercase_host(self):
        self.assertEqual(
            normalize_url("https://WWW.Boot.DEV/blog/path"), "www.boot.dev/blog/path"
        )

    def test_root_with_slash(self):
        self.assertEqual(normalize_url("https://www.boot.dev/"), "www.boot.dev")

    def test_root_without_slash(self):
        self.assertEqual(normalize_url("https://www.boot.dev"), "www.boot.dev")

    def test_strips_fragment(self):
        self.assertEqual(
            normalize_url("https://www.boot.dev/blog/path#section"),
            "www.boot.dev/blog/path",
        )

    def test_strips_query(self):
        self.assertEqual(
            normalize_url("https://www.boot.dev/blog/path?utm_source=x"),
            "www.boot.dev/blog/path",
        )

    def test_surrounding_whitespace(self):
        self.assertEqual(
            normalize_url("  https://www.boot.dev/blog/path  "),
            "www.boot.dev/blog/path",
        )

    def test_all_variants_match(self):
        urls = [
            "https://www.boot.dev/blog/path/",
            "https://www.boot.dev/blog/path",
            "http://www.boot.dev/blog/path/",
            "http://www.boot.dev/blog/path",
        ]
        self.assertEqual(len({normalize_url(u) for u in urls}), 1)


class TestGetHeadingFromHTML(unittest.TestCase):
    def test_get_heading_from_html_basic(self):
        input_body = "<html><body><h1>Test Title</h1></body></html>"
        self.assertEqual(get_heading_from_html(input_body), "Test Title")

    def test_get_heading_from_html_h2_fallback(self):
        input_body = "<html><body><h2>Fallback Title</h2></body></html>"
        self.assertEqual(get_heading_from_html(input_body), "Fallback Title")

    def test_get_heading_from_html_h1_beats_h2(self):
        input_body = "<html><body><h2>Second</h2><h1>First</h1></body></html>"
        self.assertEqual(get_heading_from_html(input_body), "First")

    def test_get_heading_from_html_strips_whitespace(self):
        input_body = "<html><body><h1>   Spaced Out   </h1></body></html>"
        self.assertEqual(get_heading_from_html(input_body), "Spaced Out")

    def test_get_heading_from_html_none(self):
        input_body = "<html><body><p>No headings here.</p></body></html>"
        self.assertEqual(get_heading_from_html(input_body), "")


class TestGetFirstParagraphFromHTML(unittest.TestCase):
    def test_get_first_paragraph_from_html_basic(self):
        input_body = "<html><body><p>First.</p><p>Second.</p></body></html>"
        self.assertEqual(get_first_paragraph_from_html(input_body), "First.")

    def test_get_first_paragraph_from_html_main_priority(self):
        input_body = """<html><body>
            <p>Outside paragraph.</p>
            <main>
                <p>Main paragraph.</p>
            </main>
        </body></html>"""
        self.assertEqual(get_first_paragraph_from_html(input_body), "Main paragraph.")

    def test_get_first_paragraph_from_html_main_without_p(self):
        input_body = """<html><body>
            <p>Outside paragraph.</p>
            <main><div>No paragraph in main.</div></main>
        </body></html>"""
        self.assertEqual(
            get_first_paragraph_from_html(input_body), "Outside paragraph."
        )

    def test_get_first_paragraph_from_html_none(self):
        input_body = "<html><body><h1>Only a heading</h1></body></html>"
        self.assertEqual(get_first_paragraph_from_html(input_body), "")


class TestGetUrlsFromHtml(unittest.TestCase):
    def test_get_urls_from_html_absolute(self):
        input_url = "https://crawler-test.com"
        input_body = '<html><body><a href="https://crawler-test.com"><span>Boot.dev</span></a></body></html>'
        actual = get_urls_from_html(input_body, input_url)
        expected = ["https://crawler-test.com"]
        self.assertEqual(actual, expected)

    def test_get_urls_from_html_relative(self):
        input_url = "https://crawler-test.com"
        input_body = (
            '<html><body><a href="/path/one"><span>Boot.dev</span></a></body></html>'
        )
        actual = get_urls_from_html(input_body, input_url)
        expected = ["https://crawler-test.com/path/one"]
        self.assertEqual(actual, expected)

    def test_get_urls_from_html_multiple(self):
        input_url = "https://crawler-test.com"
        input_body = """
        <html><body>
            <a href="/path/one">One</a>
            <div><a href="https://other.com/path/two">Two</a></div>
            <a href="three">Three</a>
        </body></html>
        """
        actual = get_urls_from_html(input_body, input_url)
        expected = [
            "https://crawler-test.com/path/one",
            "https://other.com/path/two",
            "https://crawler-test.com/three",
        ]
        self.assertEqual(actual, expected)

    def test_get_urls_from_html_missing_href(self):
        input_url = "https://crawler-test.com"
        input_body = (
            '<html><body><a>No link here</a><a href="/real">Real</a></body></html>'
        )
        actual = get_urls_from_html(input_body, input_url)
        expected = ["https://crawler-test.com/real"]
        self.assertEqual(actual, expected)

    def test_get_urls_from_html_none(self):
        input_url = "https://crawler-test.com"
        input_body = "<html><body><p>No links at all</p></body></html>"
        actual = get_urls_from_html(input_body, input_url)
        self.assertEqual(actual, [])


class TestGetImagesFromHtml(unittest.TestCase):
    def test_get_images_from_html_relative(self):
        input_url = "https://crawler-test.com"
        input_body = '<html><body><img src="/logo.png" alt="Logo"></body></html>'
        actual = get_images_from_html(input_body, input_url)
        expected = ["https://crawler-test.com/logo.png"]
        self.assertEqual(actual, expected)

    def test_get_images_from_html_absolute(self):
        input_url = "https://crawler-test.com"
        input_body = '<html><body><img src="https://cdn.example.com/logo.png" alt="Logo"></body></html>'
        actual = get_images_from_html(input_body, input_url)
        expected = ["https://cdn.example.com/logo.png"]
        self.assertEqual(actual, expected)

    def test_get_images_from_html_multiple(self):
        input_url = "https://crawler-test.com"
        input_body = """
        <html><body>
            <img src="/logo.png" alt="Logo">
            <div><img src="https://cdn.example.com/banner.jpg"></div>
        </body></html>
        """
        actual = get_images_from_html(input_body, input_url)
        expected = [
            "https://crawler-test.com/logo.png",
            "https://cdn.example.com/banner.jpg",
        ]
        self.assertEqual(actual, expected)

    def test_get_images_from_html_missing_src(self):
        input_url = "https://crawler-test.com"
        input_body = '<html><body><img alt="No src"><img src="/real.png"></body></html>'
        actual = get_images_from_html(input_body, input_url)
        expected = ["https://crawler-test.com/real.png"]
        self.assertEqual(actual, expected)

    def test_extract_page_data_basic(self):
        input_url = "https://crawler-test.com"
        input_body = """<html><body>
            <h1>Test Title</h1>
            <p>This is the first paragraph.</p>
            <a href="/link1">Link 1</a>
            <img src="/image1.jpg" alt="Image 1">
        </body></html>"""
        actual = extract_page_data(input_body, input_url)
        expected = {
            "url": "https://crawler-test.com",
            "heading": "Test Title",
            "first_paragraph": "This is the first paragraph.",
            "outgoing_links": ["https://crawler-test.com/link1"],
            "image_urls": ["https://crawler-test.com/image1.jpg"],
        }
        self.assertEqual(actual, expected)

    def test_extract_page_data_empty_page(self):
        input_url = "https://crawler-test.com"
        input_body = "<html><body></body></html>"
        actual = extract_page_data(input_body, input_url)
        expected = {
            "url": "https://crawler-test.com",
            "heading": "",
            "first_paragraph": "",
            "outgoing_links": [],
            "image_urls": [],
        }
        self.assertEqual(actual, expected)

    def test_extract_page_data_main_paragraph_and_h2(self):
        input_url = "https://crawler-test.com"
        input_body = """<html><body>
            <h2>Fallback Heading</h2>
            <p>Outside main.</p>
            <main><p>Inside main.</p></main>
        </body></html>"""
        actual = extract_page_data(input_body, input_url)
        self.assertEqual(actual["heading"], "Fallback Heading")
        self.assertEqual(actual["first_paragraph"], "Inside main.")

    def test_extract_page_data_multiple_and_absolute_links(self):
        input_url = "https://crawler-test.com/blog/post"
        input_body = """<html><body>
            <a href="/about">About</a>
            <a href="https://other.com/page">Other</a>
            <a href="next">Next</a>
            <a>No href</a>
            <img src="pic.png">
            <img alt="no src">
        </body></html>"""
        actual = extract_page_data(input_body, input_url)
        self.assertEqual(
            actual["outgoing_links"],
            [
                "https://crawler-test.com/about",
                "https://other.com/page",
                "https://crawler-test.com/blog/next",
            ],
        )
        self.assertEqual(
            actual["image_urls"], ["https://crawler-test.com/blog/pic.png"]
        )


if __name__ == "__main__":
    unittest.main()
