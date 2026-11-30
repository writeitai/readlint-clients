# Preview an article with Draftbox

Draftbox is a command-line tool for sharing a fixed preview of a Markdown article. It saves the article and its images, then uploads that copy to a preview server. We call the saved copy a stamp.

When you send a reviewer a page that changes as you edit, their comments can refer to text you have already removed. Draftbox gives each uploaded stamp its own link. The page at that link stays the same while you keep editing your local draft.

## Save and send a preview

Run `draftbox seal` in the article's directory to save a stamp. Send that stamp to the preview server to get its link. Share the link with the reviewer so their comments refer to the version you sent.

A shared document also lets people review a draft, and its version history can help recover earlier text. A Draftbox preview is useful when the article's source already lives in Markdown and you want the review page to match one saved version, including its images.

## Send a revised version

After changing the article, run `draftbox seal` again and upload the new stamp. Share the new link and keep the old one in the review notes. This lets you connect each set of comments to the version the reviewer read.
