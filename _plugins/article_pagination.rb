# frozen_string_literal: true

require "date"

module ProfessionalSite
  class ArticlePagination < Jekyll::Generator
    priority :normal

    def generate(site)
      archive = site.pages.find { |page| page.data["article_archive"] }
      return unless archive

      per_page = (site.config["article_pagination"] || {}).fetch("per_page", 10)
      unless per_page.is_a?(Integer) && per_page.positive?
        raise Jekyll::Errors::FatalException, "article_pagination.per_page must be a positive integer"
      end

      # Keep input order for equal publication dates, including across boundaries.
      articles = (site.data["articles"] || []).each_with_index.sort_by do |article, index|
        [-Date.iso8601(article.fetch("date")).jd, index]
      end.map(&:first)
      site.data["articles_ordered"] = articles
      total_pages = [(articles.length + per_page - 1) / per_page, 1].max
      original_data = archive.data.dup

      (1..total_pages).each do |number|
        page = if number == 1
                 archive
               else
                 Jekyll::PageWithoutAFile.new(site, site.source, "articles/page/#{number}", "index.html")
               end
        if number > 1
          page.data = original_data.dup
          page.data["article_archive"] = false
          page.data["title"] = "#{original_data['title']} — Page #{number}"
          page.data["permalink"] = page_url(number)
          page.content = archive.content
          site.pages << page
        end
        page.data["article_items"] = articles.slice((number - 1) * per_page, per_page) || []
        page.data["pagination"] = {
          "page" => number,
          "total_pages" => total_pages,
          "total_articles" => articles.length,
          "previous_url" => number > 1 ? page_url(number - 1) : nil,
          "next_url" => number < total_pages ? page_url(number + 1) : nil,
        }
      end
    end

    private

    def page_url(number)
      number == 1 ? "/articles/" : "/articles/page/#{number}/"
    end
  end
end
