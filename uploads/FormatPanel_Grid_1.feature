Feature: Grid Format Panel
  Scenario: Format panel General Settings
    When I open dossier by its ID "B5B6D9F611EA07077A040080EFC51258"

    # Ensure we're on General Settings in the Format panel
    When I switch to the Format Panel tab
    And I switch to Grid tab in Format Panel
    And I expand "Layout" section

    # Test grid banding
    And I click Enable Banding check box under Layout section
    Then the grid cell in visualization "Visualization 1" at "3", "2" has style "background-color" with value "rgba(249, 249, 249, 1)"

    # Test enabling outline mode
    And I click Enable Outline check box under Layout section
    Then the grid visualization "Visualization 1" has object "Month" with outline mode toggle

    # Test grid template colors
    When I expand "Template" section
    And I click the grid template color "Blue" under Template section
    Then the grid cell in visualization "Visualization 1" at "1", "1" has style "border-bottom-color" with value "rgba(28, 141, 212, 1)"

    And I click the grid template color "Dark Blue" under Template section
    Then the grid cell in visualization "Visualization 1" at "1", "1" has style "border-bottom-color" with value "rgba(25, 59, 103, 1)"

    And I click the grid template color "Emerald" under Template section
    Then the grid cell in visualization "Visualization 1" at "1", "1" has style "border-bottom-color" with value "rgba(56, 174, 111, 1)"

    And I click the grid template color "Orange" under Template section
    Then the grid cell in visualization "Visualization 1" at "1", "1" has style "border-bottom-color" with value "rgba(230, 153, 18, 1)"

    And I click the grid template color "Gray" under Template section
    Then the grid cell in visualization "Visualization 1" at "1", "1" has style "border-bottom-color" with value "rgba(171, 171, 171, 1)"

    # Test grid styles
    When I click the grid style "classic" under Template section
    Then the grid cell in visualization "Visualization 1" at "1", "1" has style "background-color" with value "rgba(245, 245, 245, 1)"

    And I click the grid style "flat" under Template section
    Then the grid cell in visualization "Visualization 1" at "1", "1" has style "background-color" with value "rgba(255, 255, 255, 1)"

    # Change the grid font to "Verdana"
    When I switch to Text format tab in Format Panel
    # to make the tooltip disappear
    And I switch to the Format Panel tab
    And I change the font to "Verdana" from the font pull down list
    Then the grid cell in visualization "Visualization 1" at "1", "1" has style "font-family" with value "Verdana"

    # Make the grid font bold
    When I select bold for the font style
    Then the grid cell in visualization "Visualization 1" at "1", "1" has style "font-weight" with value "700"

    # Make the grid font italic
    When I select italic for the font style
    Then the grid cell in visualization "Visualization 1" at "1", "1" has style "font-style" with value "italic"

    # Make the grid font underline
    When I select underline for the font style
    Then the grid cell in visualization "Visualization 1" at "1", "1" has style "text-decoration" with value "underline"

    # Make the grid font strikethrough
    When I select strikethrough for the font style
    Then the grid cell in visualization "Visualization 1" at "1", "1" has style "text-decoration" with value "line-through"

    # Test font size changes
    When I change the font size to "12" by typing in the font size input field
    Then the grid cell in visualization "Visualization 1" at "1", "1" has style "font-size" with value "16px"

    # Test changing the grid font color to a built-in color
    When I open the font color picker
    Then I pause execution for 3 seconds
    And I switch the color picker to swatch mode
    And I select the built-in color "#AADED7" in the color picker
    And I close the font color picker
    Then the grid cell in visualization "Visualization 1" at "1", "1" has style "color" with value "rgba(170, 222, 215, 1)"

    # Test changing the grid font color to a hex color
    When I open the font color picker
    Then I pause execution for 3 seconds
    And I switch the color picker to palette mode
    And I set the hex color "5dcc49" in the color picker palette mode
    And I close the font color picker
    Then the grid cell in visualization "Visualization 1" at "1", "1" has style "color" with value "rgba(93, 204, 73, 1)"

    # Test grid padding options
    When I switch to Grid tab in Format Panel
    And I expand "Spacing" section
    And I select "small" cell padding under Spacing section
    Then the grid cell in visualization "Visualization 1" at "1", "1" has style "padding" with value "3.06667px 6px"
    And I select "medium" cell padding under Spacing section
    Then the grid cell in visualization "Visualization 1" at "1", "1" has style "padding" with value "6.93333px 14px"
    And I select "large" cell padding under Spacing section
    Then the grid cell in visualization "Visualization 1" at "1", "1" has style "padding" with value "8px 16px"

    # Test column fit options
    When I change grid column size fit to "Fit to Content" under Spacing section
    Then the grid cell in visualization "Visualization 1" at "3", "1" has style "width" with value "292.922px"
    When I change grid column size fit to "Fixed" under Spacing section
    And I change grid column size target to "All columns" under Spacing section
    And I change grid column size fixed inches to "1.79" under Spacing section

    Then the grid cell in visualization "Visualization 1" at "3", "1" has style "width" with value "312px"
    When I change grid column size fit to "Fit to Container" under Spacing section
    Then the grid cell in visualization "Visualization 1" at "3", "1" has style "width" with value "499.414px"

    # Test row fit options
    When I change grid row size fit to "Fixed" under Spacing section
    And I change grid row size fixed inches to "0.52" under Spacing section
    Then the grid cell in visualization "Visualization 1" at "3", "1" has style "height" with value "33px"
    When I change grid row size fit to "Fit to Content" under Spacing section
    Then the grid cell in visualization "Visualization 1" at "3", "1" has style "height" with value "20.7969px"

  @TC24298 @grid @titleAndContainerFormat