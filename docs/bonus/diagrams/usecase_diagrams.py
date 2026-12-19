"""SRS v2.0 Figures 5 and 6: use case diagrams for the five new FRs (yellow = new)."""
from uml import Svg


def legend(svg, x, y):
    svg.ellipse(x + 20, y, 18, 10, '#fff7cc', '#b08900')
    svg.text(x + 46, y + 4, 'New in SRS v2.0 (FR-21 to FR-25)', size=11)
    svg.ellipse(x + 330, y, 18, 10)
    svg.text(x + 356, y + 4, 'Existing use case (SRS v1.0)', size=11)


def student():
    s = Svg(1080, 600, 'Figure 5: Student use cases added in SRS v2.0')
    s.boundary(250, 50, 800, 500, 'Internship & Career Portal')
    s.actor(110, 230, 'Student')
    A, B = 470, 840
    rows = {'browse': 120, 'gap': 230, 'fav': 340, 'notif': 450}
    s.usecase(A, rows['browse'], 'Browse and Search\nOpportunities')
    s.usecase(A, rows['gap'], 'Analyze Skill Gaps')
    s.usecase(A, rows['fav'], 'Save or Remove\nFavorites')
    s.usecase(A, rows['notif'], 'View Notifications')
    s.usecase(B, rows['browse'], 'UC-13 Sort Opportunities\nby Skill Match (FR-21)', new=True, rx=128)
    s.usecase(B, rows['gap'], 'Calculate Skill Match', rx=105)
    s.usecase(B, rows['fav'], 'UC-15 View Closing-Soon\nReminders (FR-23)', new=True, rx=128)
    s.usecase(B, rows['notif'], 'UC-14 Mark All\nNotifications Read (FR-22)', new=True, rx=128)
    for y in rows.values():
        s.line(128, 270, A - 118, y)
    s.stereo_line(B - 128, rows['browse'], A + 118, rows['browse'], '«extend»')
    s.stereo_line(B, rows['browse'] + 27, B, rows['gap'] - 27, '«include»')
    s.stereo_line(A + 118, rows['gap'], B - 105, rows['gap'], '«include»')
    s.stereo_line(B - 128, rows['fav'], A + 118, rows['fav'], '«extend»')
    s.stereo_line(B - 128, rows['notif'], A + 118, rows['notif'], '«extend»')
    legend(s, 260, 575)
    s.save('fig5_student_usecases_v2.svg')


def recruiter():
    s = Svg(1240, 560, 'Figure 6: Recruiter use cases added in SRS v2.0')
    s.boundary(250, 50, 960, 460, 'Internship & Career Portal')
    s.actor(110, 210, 'Recruiter')
    A, B, C = 470, 820, 1090
    rows = {'manage': 120, 'review': 260, 'notif': 400}
    s.usecase(A, rows['manage'], 'Manage Opportunity\nListings')
    s.usecase(A, rows['review'], 'Review Applicants')
    s.usecase(A, rows['notif'], 'View Notifications')
    s.usecase(B, rows['manage'], 'UC-16 Duplicate Listing\nas Draft (FR-24)', new=True, rx=125)
    s.usecase(B, rows['review'], 'UC-17 Export Applicants\nas CSV (FR-25)', new=True, rx=125)
    s.usecase(B, rows['notif'], 'UC-14 Mark All\nNotifications Read (FR-22)', new=True, rx=125)
    s.usecase(C, 190, 'Verify Listing\nOwnership', rx=95)
    for y in rows.values():
        s.line(128, 250, A - 118, y)
    s.stereo_line(B - 125, rows['manage'], A + 118, rows['manage'], '«extend»')
    s.stereo_line(B - 125, rows['review'], A + 118, rows['review'], '«extend»')
    s.stereo_line(B - 125, rows['notif'], A + 118, rows['notif'], '«extend»')
    s.stereo_line(B + 110, rows['manage'] + 14, C - 70, 190 - 18, '«include»')
    s.stereo_line(B + 110, rows['review'] - 14, C - 70, 190 + 18, '«include»')
    legend(s, 260, 535)
    s.save('fig6_recruiter_usecases_v2.svg')


if __name__ == '__main__':
    student()
    recruiter()
