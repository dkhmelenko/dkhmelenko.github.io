# frozen_string_literal: true

require "uri"

module ProfessionalSite
  module VideoFilters
    def youtube_video_id(value)
      uri = URI.parse(value.to_s)
      return unless uri.is_a?(URI::HTTPS)

      id = case uri.host&.downcase
           when "youtube.com", "www.youtube.com", "m.youtube.com"
             return unless uri.path == "/watch"
             URI.decode_www_form(uri.query.to_s).to_h["v"]
           when "youtu.be", "www.youtu.be"
             uri.path.delete_prefix("/")
           end
      id if id && id.match?(/\A[A-Za-z0-9_-]{11}\z/)
    rescue URI::InvalidURIError, ArgumentError
      nil
    end
  end
end

Liquid::Template.register_filter(ProfessionalSite::VideoFilters)
